"""Exercise actual V1 routes and the installed mobile decoder in three separate lab instances."""

import argparse
import json
from collections import Counter
from pathlib import Path

from fastapi.testclient import TestClient

from scripts.rating_lab import POLICY, lab
from scripts.readiness import COMPARE, DOCS, digest, js

MOBILE = COMPARE.replace(
    "conditions:[]", "conditions:require('./src/profile/types.ts').CONDITION_OPTIONS.map(c=>c.id)"
).replace(
    "const result={};",
    """
const {decodeRating}=require('./src/api/rating.ts');
const {measuredHighs,ratingPreview}=require('./src/api/preview.ts');
for(const row of rows){
  const decoded=decodeRating(row);
  if(row.score.rating) {
    const view=ratingPreview(decoded);
    if(view.show===row.score.rating.withheld) throw Error('visibility mismatch');
    if(row.score.rating.state==='provisional_nutrition' && !view.text.includes('Ingredient information')) throw Error('provisional copy');
    if(row.score.rating.state==='partial_nutrition' && !view.text.includes('Partial nutrition')) throw Error('partial copy');
  }
  if(JSON.stringify(decoded)!==JSON.stringify(row)) throw Error('decoder changed '+row.product.barcode);
  if(measuredHighs(row).length!==row.score.nutrients.filter(n=>n.kind==='negative' && n.level==='high').length)
    throw Error('warning mismatch '+row.product.barcode);
}
const result={};
""",
)


def inspect_product(r, ref, active):
    score = r["score"]
    projected = ref["preview" if active else "legacy"]
    assert r["rank"] == projected["rank"]
    assert score["score"] == projected["rating"]
    assert r["assessment"]["state"] == ref["state"]
    if not active:
        assert "rating" not in score
        return
    assert score["rating"] == {"version": "1.0.0", "policy": POLICY, "state": ref["state"], "withheld": not ref["show"]}
    if not ref["show"]:
        assert score["score"] is None and score["verdict"] == "unknown" and r["rank"] is None
        assert all(flag["penalty"] == 0 for flag in score["processing"])
        assert score["breakdown"] == {
            "nutrition": None,
            "additive_penalty": 0,
            "processing_penalty": 0,
            "caps_applied": [],
        }


def capture(path, mode, refs):
    active = mode == POLICY
    products = []
    choices = []
    with TestClient(lab(path, mode)) as client:
        service = client.app.state.service
        stored = dict(service.repo._conn.execute("SELECT barcode,score FROM products"))
        assert len(stored) == len(refs) == 930
        for code, ref in refs.items():
            assert stored[code] == ref["stored"]
            url = "/v1/products/" + code
            response = client.get(url)
            assert response.status_code == 200
            r = response.json()
            inspect_product(r, ref, active)
            assert r["product"]["barcode"] == code
            products.append(r)
            alts = client.get(url + "/alternatives").json()
            assert len(alts) == min(3, ref["preview" if active else "legacy"]["candidates"])
            for alt in alts:
                other = refs[alt["product"]["barcode"]]
                assert ref["population"] == other["population"] and ref["category"] == other["category"]
                assert alt["score"]["score"] > r["score"]["score"]
                if active:
                    assert other["show"] and not alt["score"]["rating"]["withheld"]
            choices.append(alts)
            if active:
                opt = client.get(url + "?review=true").json()
                opt.pop("declaration_review")
                assert opt == r
        by_code = {r["product"]["barcode"]: {**r, "rank": None} for r in products}
        for group in choices:
            for alt in group:
                assert alt == by_code[alt["product"]["barcode"]]
        # Check search serialization against the corresponding single-item projection.
        for query in ("mayonnaise", "milk", "sugar", "chocolate", "cream", "butter"):
            matches = client.get("/v1/search", params={"q": query, "limit": 50}).json()
            for item in matches:
                assert item == by_code[item["product"]["barcode"]]
        assert stored == dict(service.repo._conn.execute("SELECT barcode,score FROM products"))
    return products, choices, js(products, MOBILE, validate=False)


def verify(path, out):
    refs = {
        r["barcode"]: r
        for r in map(json.loads, (DOCS / "phase-2b4a-products.jsonl").read_text(encoding="utf8").splitlines())
    }
    before, old, alerts = capture(path, None, refs)
    assert digest(alerts) == json.loads((DOCS / "phase-2b4a-impact.json").read_text())["including_conditions"]
    active, new, current = capture(path, POLICY, refs)
    assert current == alerts
    assert (before, old, alerts) == capture(path, "legacy", refs)
    report = []
    totals = {"real": Counter(), "demo": Counter()}
    for a, b, x, y in zip(before, active, old, new, strict=True):
        p = a["product"]
        code = p["barcode"]
        ref = refs[code]
        assert all(a[k] == b[k] for k in ("product", "evidence", "assessment"))
        assert all(a["score"][k] == b["score"][k] for k in ("nutrients", "additives", "method_version", "missing"))
        if ref["show"]:
            assert a["score"] == {k: v for k, v in b["score"].items() if k != "rating"}
        count = totals[ref["population"]]
        count.update([ref["state"]])
        count["rated"] += ref["stored"] is not None
        count["lost_last"] += bool(ref["show"] and x and not y)
        count["withheld_existing"] += ref["stored"] is not None and not ref["show"]
        count["percent_changed"] += bool(
            a["rank"] and b["rank"] and a["rank"]["better_than_percent"] != b["rank"]["better_than_percent"]
        )
        report.append(
            {
                "barcode": code,
                "name": p["name"],
                "category": p["category"],
                "population": ref["population"],
                "stored": ref["stored"],
                "state": ref["state"],
                "reason": None if ref["show"] else b["score"]["reason"],
                "legacy": a["score"]["score"],
                "public": b["score"]["score"],
                "legacy_rank": a["rank"],
                "rank": b["rank"],
                "legacy_alternatives": [i["product"]["barcode"] for i in x],
                "alternatives": [i["product"]["barcode"] for i in y],
                "warnings_equal": True,
                "rollback_equal": True,
            }
        )
    out.mkdir(exist_ok=True, parents=True)
    (out / "phase-2b4b-comparison.jsonl").write_text(
        "".join(json.dumps(r, sort_keys=True) + "\n" for r in report), encoding="utf8", newline="\n"
    )
    print(totals)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    verify(args.snapshot, args.out)
