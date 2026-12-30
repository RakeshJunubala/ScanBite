"""Replay frozen comparisons, development HTTP routes and fictional on-device filters."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean, median
from time import perf_counter

from fastapi.testclient import TestClient

from app.comparability import family
from app.recommendations import Engine
from scripts.rating_lab import POLICY, lab
from scripts.readiness import DOCS, js
from scripts.recommendation_lab import attach

SAMPLE = [
    "8901063004139",
    "8906131685029",
    "7622202225512",
    "8906009079165",
    "8901058000252",
    "8901725005986",
    "8901058000269",
    "8901058000290",
    "8901595851218",
    "8901499008244",
    "8901499008183",
    "8904335604150",
    "8901030872693",
    "8906002000494",
    "8901058016222",
    "8906006783058",
    "3948764012273",
    "3948764032271",
    "8904132975408",
    "8901262010016",
    "8901262010320",
    "8901262020015",
    "8901491101844",
    "8904004400014",
    "8901242112303",
    "8901058003079",
    "8906131681120",
    "8908006217083",
    "8908006217090",
    "8908006217915",
    "7622202225598",
    "8901030735097",
    "89000816",
    "8901030980053",
    "8901063093287",
]
LOCAL = """
const {readSuggestions,localOptions}=require('./src/api/recommendations.ts');
const rows=JSON.parse(require('fs').readFileSync(0,'utf8'));
const profiles={peanut:{allergies:['peanut']},vegan:{diets:['vegan']},mixed:{allergies:['peanut'],diets:['vegetarian']}};
const out=rows.map(([s,r])=>{
 const valid=readSuggestions(s,r);
 if(!valid) throw Error('Invalid contract '+r.barcode);
 return Object.fromEntries(Object.entries(profiles).map(([key,p])=>{
 const items=localOptions(valid.items,{conditions:[],allergies:[],diets:[],...p},'overall');
 return [key,items.map(x=>x.candidate.product.barcode)];
 }));
});
process.stdout.write(JSON.stringify(out));
"""


def stats(values):
    return {
        "mean": round(mean(values), 3),
        "median": median(values),
        "min": min(values),
        "p95": sorted(values)[int(0.95 * (len(values) - 1))],
        "max": max(values),
    }


def evaluate(path, out):
    refs = {r["barcode"]: r for r in map(json.loads, (DOCS / "phase-2b4b-comparison.jsonl").read_text().splitlines())}
    real = [r for r in refs.values() if r["population"] == "real"]
    baseline = {
        "real": len(real),
        "legacy_rated": sum(r["legacy"] is not None for r in real),
        "eligible": sum(r["public"] is not None for r in real),
        "legacy_ranks": sum(bool(r["legacy_rank"]) for r in real),
        "eligible_ranks": sum(bool(r["rank"]) for r in real),
        "legacy_alts": sum(bool(r["legacy_alternatives"]) for r in real),
        "eligible_alts": sum(bool(r["alternatives"]) for r in real),
        "lost_last": sum(
            bool(r["public"] is not None and r["legacy_alternatives"] and not r["alternatives"]) for r in real
        ),
        "percent_changed": sum(
            bool(r["rank"] and r["legacy_rank"]["better_than_percent"] != r["rank"]["better_than_percent"])
            for r in real
            if r["legacy_rank"]
        ),
    }
    assert tuple(baseline.values()) == (922, 735, 532, 583, 425, 586, 416, 7, 343)
    demo = [r for r in refs.values() if r["population"] == "demo"]
    summary = {
        "baseline": baseline,
        "demo": {
            "total": len(demo),
            "legacy": sum(bool(r["legacy_alternatives"]) for r in demo),
            "controlled": sum(bool(r["alternatives"]) for r in demo),
            "new": 0,
        },
    }
    assert len(demo) == 8 and len(refs) == 930
    records = []
    reviews = []
    examples = {}
    perf = defaultdict(list)
    with TestClient(attach(lab(path, POLICY))) as client:
        svc = client.app.state.service
        sources = {k: svc.lookup(k) for k in refs}
        engine = Engine(svc)
        start = perf_counter()
        engine.index()
        cold = round((perf_counter() - start) * 1000, 2)
        counts = Counter(family(s.product) for s in sources.values())
        summary["matching_groups"] = [
            [c for c, s in sources.items() if family(s.product) == k] for k, n in counts.items() if n > 1
        ]
        for threshold in (1, 5, 10):
            metrics = Counter()
            exclusions = Counter()
            categories = Counter()
            numbers = []
            points = []
            batch = []
            batchrows = []
            for code, s in sources.items():
                ref = refs[code]
                r, why, times = engine.evaluate(s, threshold)
                items = r["items"]
                record = {
                    "barcode": code,
                    "population": ref["population"],
                    "threshold": threshold,
                    "state": r["state"],
                    "subtype": r["subtype"],
                    "excluded": why,
                    "direct": [],
                    "adjacent": [],
                    "discovery": [],
                }
                records.append(record)
                url = "/v1/products/" + code + "/recommendations"
                if ref["population"] == "demo":
                    assert not items
                    if threshold == 5:
                        assert client.get(url).status_code == 404
                    continue
                if threshold == 5:
                    t = perf_counter()
                    response = client.get(url)
                    elapsed = (perf_counter() - t) * 1000
                    assert response.status_code == 200 and response.json() == r
                    perf["warm_selection_ms"].append(round(times[0], 4))
                    perf["ranking_serialization_ms"].append(round(times[1], 4))
                    perf["http_ms"].append(round(elapsed, 3))
                    perf["bytes"].append(len(response.content))
                    batch.append([s.model_dump(mode="json"), r])
                    batchrows.append(record)
                    if code in SAMPLE:
                        reviews.append(
                            {
                                "barcode": code,
                                "name": s.product.name,
                                "legacy": ref["legacy_alternatives"],
                                "controlled": ref["alternatives"],
                                "state": r["state"],
                                "basis": r["basis"],
                                "subtype": r["subtype"],
                                "items": [
                                    {
                                        **{k: v for k, v in i.items() if k != "candidate"},
                                        "barcode": i["candidate"]["product"]["barcode"],
                                        "name": i["candidate"]["product"]["name"],
                                    }
                                    for i in items
                                ],
                            }
                        )
                    if code in {"8908006217083", "8906131685029", "89000816"}:
                        examples[code] = {
                            "source": s.model_dump(mode="json", exclude={"evidence": {"history"}}),
                            "response": r,
                        }
                exclusions.update(why)
                residual = (
                    "source_evidence"
                    if r["state"] == "insufficient_evidence" and not why.get("evidence")
                    else "not_comparable"
                )
                exclusions[residual] += 921 - sum(why.values()) - len(items)
                if ref["alternatives"] and not items:
                    metrics["lost_" + r["state"]] += 1
                discovery = r["source_score"] is None
                if not discovery:
                    metrics["eligible_unclassified"] += r["subtype"] is None
                    metrics[r["state"]] += 1
                    metrics["lost_vs_controlled"] += bool(ref["alternatives"] and not items)
                    metrics["gained_vs_controlled"] += bool(items and not ref["alternatives"])
                    numbers.append(len(items))
                    if items:
                        categories[ref["category"]] += 1
                    metrics["direct_sources"] += any(i["relation"] == "direct" for i in items)
                    metrics["adjacent_sources"] += any(i["relation"] == "adjacent" for i in items)
                elif items:
                    metrics["discovery_sources"] += 1
                    metrics["discovery_items"] += len(items)
                for i in items:
                    target = i["candidate"]["product"]["barcode"]
                    assert (
                        target != code and refs[target]["population"] == "real" and refs[target]["state"] == "eligible"
                    )
                    record["discovery" if discovery else i["relation"]].append(target)
                    if not discovery:
                        assert i["points"] >= threshold
                        points.append(i["points"])
                        metrics[i["relation"] + "_items"] += 1
                        metrics["tradeoffs"] += any(d["effect"] == "tradeoff" for d in i["changes"])
                        metrics["missing_pairs"] += bool(i["missing"])
            if threshold == 5:
                outcomes = js(batch, LOCAL, validate=False)
                profiles = defaultdict(Counter)
                for row, results in zip(batchrows, outcomes, strict=True):
                    row["fictional"] = results
                    for key, codes in results.items():
                        if row["state"] == "matches":
                            profiles[key]["remaining_items"] += len(codes)
                            profiles[key]["remaining_sources"] += bool(codes)
                            profiles[key]["all_filtered"] += not codes
                summary["profiles"] = profiles
            summary[threshold] = {
                "counts": metrics,
                "exclusions": exclusions,
                "categories": categories,
                "points": stats(points),
                "items": len(points),
                "per_eligible_source": stats(numbers),
                "per_real_source": stats(numbers + [0] * (922 - len(numbers))),
                "without_numerical": 922 - metrics["matches"],
            }
    out.mkdir(parents=True, exist_ok=True)
    for suffix, content in [
        ("impact", summary),
        ("performance", {"cold_index_ms": cold, **{k: stats(v) for k, v in perf.items()}}),
        ("examples", examples),
        ("inspection", reviews),
    ]:
        (out / f"phase-2d-{suffix}.json").write_text(
            json.dumps(content, indent=2) + "\n", encoding="utf8", newline="\n"
        )
    (out / "phase-2d-results.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in records), encoding="utf8", newline="\n"
    )
    print(baseline, summary["profiles"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    evaluate(args.snapshot, args.out)
