"""Read a disposable DB and compare normal, historical and independently gated previews."""

import argparse
import hashlib
import json
import sqlite3
import subprocess
from collections import Counter
from contextlib import closing
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.declaration_recovery import PREVIEW
from app.declaration_review import review_assessment
from app.main import create_app
from app.repository import ProductRepository
from app.service import MIN_CATEGORY_FOR_RANK, ProductService
from scripts.assess_declarations import COMPARE, ROOT
from scripts.review_warnings import difference

DOCS = ROOT / "docs"
BASE = "dc944a799a531d30efcb4056c4e1c57a350a020fb250426cf3e3f59aca5d27c4"
ALERTS = "5f873206bcbc0796382d82667efbdfada3d3a47012a57aec3b48830f5a46bbf4"

CASES = {
    "8901030980053 peanut": (
        "Confirmed new false negative",
        "ROASTED PEANUTS (91%)",
        "Ingredient header buried after marketing text. Recover the explicit ingredient.",
    ),
    "8901063016873 gluten": (
        "Parser defect",
        "REFINED WHEAT FLOUR MAIDA)",
        "Unmatched close after named wheat flour. Recover the initial flour.",
    ),
    "8901063092853 treenut": (
        "Requires external evidence",
        "CASHEW BUTS (4.5%)",
        "Likely OCR damage. Check actual nut wording against a pack before normalizing.",
    ),
    "8901192001207 gluten": (
        "Genuine uncertainty",
        "same Gluten, Soy",
        "QR instructions interrupt a facility precaution. Check original layout before assigning contact scope.",
    ),
    "8901499009708 soy": (
        "Confirmed new false negative",
        "CONTAINS OATS, SOY&MILK",
        "Broken nesting swallows a complete allergen header. Recover explicit contains.",
    ),
    "8901719134937 soy": (
        "Requires external evidence",
        "SOY LETHIN",
        "Soy is legible but the emulsifier and closing bracket are damaged. Check pack, avoid guessing the additive.",
    ),
    "8901725012953 gluten": (
        "Parser defect",
        "REFINED WHEAT FLOUR NED",
        "Lost separator after explicit flour. Recover leading wheat only.",
    ),
    "8901725016234 gluten": (
        "Requires external evidence",
        "MAIDA REFINED WHEN FLOUR",
        "Damaged grain name. Confirm source grain before mapping maida.",
    ),
    "8901725018016 soy": (
        "Unresolved",
        "Deflated Soya",
        "Unusual compound wording suggests OCR. Verify the exact protein source.",
    ),
    "8904071704527 peanut": (
        "Taxonomy difference",
        "factory that handles Peanuts",
        "Factory handling supports possible contact. Recover precaution only.",
    ),
    "8904327600405 soy": (
        "Parser defect",
        "Contains Peanuts And Soya",
        "Product title runs into explicit allergen declaration. Recover named soya.",
    ),
    "8906006783058 gluten": (
        "Taxonomy difference",
        "plant that also processes Wheat",
        "Shared plant supports possible contact. Recover precaution only.",
    ),
    "8906010501570 soy": (
        "Parser defect",
        "HYDROLYZED VEGETABLE PROTEIN SOYA)",
        "Damaged close leaves explicit soya in a seasoning list. Recover soya only.",
    ),
    "8908005144014 treenut": (
        "Confirmed new false negative",
        "Honey 20% Almonds 12%",
        "Adjacent percentages lack a comma. Recover named almonds.",
    ),
    "8908005144632 soy": (
        "Requires external evidence",
        "Soy Lecithi",
        "Truncated blend and damaged nesting. Verify emulsifier wording before normalization.",
    ),
    "8996001312506 gluten": (
        "Parser defect",
        "Refined Wheat Flour Edible Vegetable Oil",
        "Lost separator after flour. Use explicit wheat independently of uncertain malt source.",
    ),
    "8996001312506 soy": (
        "Missing vocabulary",
        "Soy Lecithin E322(i)",
        "Recover the named soy source alongside its number. Never derive soy from E322 alone.",
    ),
}


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def js(rows, source, *, validate=True):
    return json.loads(
        subprocess.check_output(
            ["node", "--require", "tsx/cjs", "-e", source, "details", "validate" if validate else "plain"],
            cwd=ROOT / "mobile",
            input=json.dumps(rows).encode(),
        )
    )


def simulate(rows):
    # Use the repository's strict higher-score rule, separate sample population and peer threshold.
    for r in rows:
        s = r["stored"]
        group = (
            [x for x in rows if r["category"] and x["category"] == r["category"] and x["stored"] is not None]
            if s is not None
            else []
        )
        for key, pool in [("legacy", group), ("preview", [x for x in group if x["show"]] if r["show"] else [])]:
            n = len(pool)
            better = [x for x in pool if x["stored"] > s]
            rank = (
                {
                    "category": r["category"],
                    "total": n,
                    "better_than_percent": round(100 * (sum(x["stored"] < s for x in pool) / (n - 1))),
                }
                if n >= MIN_CATEGORY_FOR_RANK
                else None
            )
            if key == "legacy":
                assert r.pop("rank") == rank
            r[key] = {"rating": s if key == "legacy" or r["show"] else None, "candidates": len(better), "rank": rank}
    counts = Counter()
    for r in rows:
        a, b = r["legacy"], r["preview"]
        counts.update([r["state"]])
        counts["rated"] += a["rating"] is not None
        counts["withheld"] += a["rating"] is not None and b["rating"] is None
        counts["claims_unknown"] += bool(r["claims"])
        for key, x in [("old", a), ("new", b)]:
            counts[key + "_pairs"] += x["candidates"]
            counts[key + "_with_better"] += bool(x["candidates"])
            counts[key + "_ranked"] += bool(x["rank"])
        counts["eligible_without_better"] += r["show"] and not b["candidates"]
        counts["eligible_lost_last"] += r["show"] and bool(a["candidates"]) and not b["candidates"]
        counts["percent_changed"] += bool(
            a["rank"] and b["rank"] and a["rank"]["better_than_percent"] != b["rank"]["better_than_percent"]
        )
        counts["eligible_rank_lost"] += r["show"] and bool(a["rank"]) and not b["rank"]
    return counts


def grouping(r):
    if r["category"] == "jain":
        return "Root or animal restrictions, compound wording and local practice"
    if r["category"] in ("vegetarian", "eggetarian", "vegan"):
        return "Source or origin and compound diet wording"
    if r["category"] == "treenut" and not r["candidate_spans"]:
        return "Generic nuts trace tag"
    if r["category"] == "gluten":
        return "Malt source unspecified and separate trace"
    if r["cause"] == "missing vocabulary":
        return "Botanical alias pending review" if r["category"] == "sesame" else "Explicit soy blend"
    return "Precaution or shared facility boundary"


def run(repo, out):
    def save(name, value, lines=False):
        data = (
            "".join(json.dumps(x, sort_keys=True) + "\n" for x in value)
            if lines
            else json.dumps(value, indent=2, sort_keys=True) + "\n"
        )
        (out / ("phase-2b4a-" + name + (".jsonl" if lines else ".json"))).write_text(
            data, encoding="utf8", newline="\n"
        )

    svc = ProductService(repo)
    codes = [c for (c,) in repo._conn.execute("SELECT barcode FROM products ORDER BY barcode")]
    assert len(codes) == 930
    rows = []
    legacy = []
    changes = {r["barcode"]: r for r in json.loads((DOCS / "phase-2b4a-explanations.json").read_text(encoding="utf8"))}
    with TestClient(create_app(Settings(off_enabled=False, seed_samples=False), svc)) as client:
        for code in codes:
            path = "/v1/products/" + code
            plain = client.get(path)
            opt = client.get(path + "?review=true&policy=" + PREVIEW)
            assert plain.status_code == opt.status_code == 200
            normal = plain.json()
            assert normal == svc.lookup(code).model_dump(mode="json")
            data = opt.json()
            assert data["declaration_review"]["policy_version"] == PREVIEW
            assert normal == {k: v for k, v in data.items() if k != "declaration_review"}
            rows.append(data)
            if change := changes.pop(code, None):
                assert normal["score"]["reason"] == change["after"]
                normal["score"]["reason"] = change["before"]
            legacy.append(normal)
    assert not changes and digest(legacy) == BASE, digest(legacy)
    alerts = js(rows, COMPARE)
    assert digest(alerts) == ALERTS, digest(alerts)
    # Exercise every condition as well as all allergy and diet choices.
    all_options = COMPARE.replace(
        "conditions:[]", "conditions:require('./src/profile/types.ts').CONDITION_OPTIONS.map(c=>c.id)"
    )
    all_alerts = js(rows, all_options)
    assert all_alerts == js(legacy, all_options, validate=False)
    preview = js(
        rows,
        COMPARE.split("const result={};")[0]
        + """
 const {metadataPreview,ratingPreview,measuredHighs}=require('./src/api/preview.ts');
 for(const r of rows) {
   const high=r.score.nutrients.filter(n=>n.kind==='negative' && n.level==='high');
   if(measuredHighs(r).length!==high.length) throw Error('Missing high warning '+r.product.barcode);
 }
 process.stdout.write(JSON.stringify(rows.map(r=>({
 show:ratingPreview(r).show,
 warnings:Object.fromEntries(metadataPreview(all,r).map(a=>[a.id,a]))
 }))));
 """,
    )
    populations = {"real": [], "demo": []}
    register = []
    corrections = []
    statuses = []
    cases = []
    grouped = []
    reference = {
        (r["barcode"], r["category"]): r
        for r in map(json.loads, (DOCS / "phase-2c3-warnings.jsonl").read_text(encoding="utf8").splitlines())
        if r["still_downgrade"]
    }
    assert len(reference) == 1399
    for data, trial in zip(rows, preview, strict=True):
        p = svc.lookup(data["product"]["barcode"]).product
        code = p.barcode
        group = "demo" if p.status.value == "sample" else "real"
        history = repo.history(code) or []
        old = review_assessment(p, history)
        new = review_assessment(p, history, policy=PREVIEW)
        before = old.diets | old.allergens
        after = new.diets | new.allergens
        claims = {
            k: [
                new.signals[i].raw
                for i in d.claims
                if new.signals[i].scope == "dietary" and new.signals[i].identity != "non vegetarian"
            ]
            for k, d in new.diets.items()
            if d.status == "unknown"
        }
        assert trial["show"] == data["assessment"]["composite_eligible"], code
        populations[group].append(
            {
                "barcode": code,
                "population": group,
                "state": data["assessment"]["state"],
                "stored": data["score"]["score"],
                "category": p.category,
                "rank": data["rank"],
                "show": trial["show"],
                "claims": {k: v for k, v in claims.items() if v},
                "sources": [
                    [s.source, s.verification, s.matches_record, s.review_source, s.disputed]
                    for s in new.provenance
                    if s.scope == "dietary"
                ],
                "before": {k: v.status for k, v in before.items()},
                "after": {k: v.status for k, v in after.items()},
            }
        )
        for key, item in after.items():
            if before[key].status != item.status:
                statuses.append([code, key, before[key].status, item.status])
        for key, alert in alerts[code].items():
            other = trial["warnings"][key]
            if other != alert:
                text = p.ingredients_text
                word = "TILAK MARG" if key == "sesame" else "120"
                i = text.upper().index(word)
                corrections.append(
                    {
                        "barcode": code,
                        "category": key,
                        "before": alert,
                        "simulation": other,
                        "span": [i, i + len(word)],
                        "context": text[i - 12 : i + len(word) + 4],
                    }
                )
            diff = difference(p, new, key, alert, after[key])
            prior = reference.get((code, key))
            remains = bool(diff and diff["downgrade"])
            if remains:
                register.append(
                    {
                        "barcode": code,
                        "population": group,
                        "category": key,
                        "legacy": alert["status"],
                        "before": before[key].status,
                        "after": after[key].status,
                        "priority": diff["priority"],
                        "cause": prior["cause"] if prior else "new",
                    }
                )
            if not prior:
                continue
            assert prior["after_status"] == before[key].status
            outcome = {"barcode": code, "category": key, "after": after[key].status, "remains": remains}
            if prior["cause"] == "potential new false negative":
                classification, excerpt, reason = CASES[code + " " + key]
                i = p.ingredients_text.index(excerpt)
                cases.append(
                    {
                        **{
                            k: v
                            for k, v in prior.items()
                            if k not in {"still_downgrade", "after_status", "downgrade", "cause"}
                        },
                        **outcome,
                        "classification": classification,
                        "reason": reason,
                        "evidence_span": [i, i + len(excerpt), excerpt],
                        "review": "engineering review, shadow recovery"
                        if after[key].status != "unknown"
                        else "engineering review, deferred",
                        "uncertainty": "Recorded wording only. Original packaging and actual presence unverified.",
                        "impact": "Existing public warning retained.",
                    }
                )
            if prior["cause"] in {"parser or declaration-boundary issue", "missing vocabulary", "unresolved"}:
                grouped.append({**outcome, "baseline": prior["cause"], "group": grouping(prior)})
    assert len(cases) == 17 and len(grouped) == 84 and len(corrections) == 5
    assert {(r["barcode"], r["category"]) for r in corrections} == {
        k for k, r in reference.items() if r["cause"] == "confirmed existing false positive"
    }
    assert all(r["simulation"]["status"] == "unknown" for r in corrections)
    summary = {group: simulate(products) for group, products in populations.items()}
    for group in populations:
        subset = [r for r in register if r["population"] == group]
        summary[group]["downgrades"] = len(subset)
        summary[group]["affected"] = len({r["barcode"] for r in subset})
        summary[group]["direct"] = sum(r["priority"] == "direct allergen" for r in subset)
    assert summary["real"]["claims_unknown"] == 300
    summary.update(
        {
            "paired": len(rows),
            "decoded": len(preview),
            "alerts": digest(alerts),
            "including_conditions": digest(all_alerts),
            "normal_restored": digest(legacy),
            "changes": statuses,
            "corrections": corrections,
            "groups": Counter(r["group"] for r in grouped),
        }
    )
    out.mkdir(parents=True, exist_ok=True)
    save("impact", summary)
    save("products", populations["real"] + populations["demo"], True)
    save("warnings", register, True)
    save("cases", cases)
    save("additional", grouped)
    print(summary["real"], summary["demo"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("copy", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    repo = ProductRepository(":memory:")
    with closing(repo._conn), closing(sqlite3.connect(args.copy.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.backup(repo._conn)
        run(repo, args.out)
