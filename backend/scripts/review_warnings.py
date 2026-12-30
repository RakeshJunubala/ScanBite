"""Compare generic review output with every installed mobile alert rule on an isolated snapshot."""

import argparse
import json
import re
import sqlite3
import sys
from collections import Counter
from contextlib import closing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.declaration_review import REVIEW_POLICY, review_assessment
from app.dietary_shadow import DIETS, POLICY, assess
from app.history import events
from app.models import Product
from scripts.assess_declarations import mobile

PATTERNS = {
    "peanut": r"peanut|groundnut|moongphali",
    "treenut": r"nuts?|almond|cashew|walnut|pista|hazelnut|pecan|macadamia|badam|kaju|akhrot",
    "gluten": r"wheat|maida|atta|gluten|barley|rye|semolina|suji|sooji|rava|malt extract",
    "lactose": r"milk|lactose|whey|cream|cheese|paneer|curd|yog|khoya|butter",
    "sesame": r"sesame|til|gingelly",
    "egg": r"egg|albumen|albumin|mayonnaise",
    "soy": r"soy",
}
DIET_WORDS = r"milk|egg|album|mayonnaise|onion|garlic|ginger|potato|carrot|yam|beet|chicken|meat|fish|fat|cream|ghee|butter|whey|cheese|honey|gelatin|casein|curd|yog|paneer|lactose|prawn|ins\s*\d+|e\d+"


def classify(p, key, item, old, assessment):
    text = (p.ingredients_text or "").casefold()
    if key in DIETS and "Carmine" in old["title"] and "+91-120-" in text and text.count("120") == 1 and not p.additives:
        return (
            "confirmed existing false positive",
            "The sole 120 occurs in a contact number. Verify additive identity on the pack.",
        )
    if key == "sesame" and p.barcode == "8904132975408":
        return (
            "confirmed existing false positive",
            "Til matched Tilak Marg in a street address. Say sesame status unknown and check the label.",
        )
    if item.conflicts:
        return "conflicting evidence", "Positive and negative declarations disagree. Retain the warning."
    if key == "lactose":
        if "lactose" in text and old["status"] == "warn":
            return (
                "potential new false negative",
                "An explicit lactose token is inside damaged punctuation. Verify the original grouping.",
            )
        return (
            "requires external evidence",
            "Dairy wording or a trace tag cannot establish lactose content. Say dairy reported, lactose content unknown.",
        )
    if key in DIETS:
        if old["status"] == "caution":
            return (
                "genuine uncertainty",
                "Legacy precaution about ingredient origin or practice. Keep the precaution visible.",
            )
        if any(s.kind in {"cross_contact", "may_contain"} for s in assessment.signals):
            return (
                "parser or declaration-boundary issue",
                "Legacy whole-list matching may include trace wording. Check the warning against each clause.",
            )
        return (
            "unresolved",
            "Check the legacy word or additive match against unresolved ingredients, tags and profile exclusions.",
        )
    if item.facility or item.traces:
        return (
            "parser or declaration-boundary issue",
            "Precautionary scope detected. Check for a separate direct declaration before downgrading.",
        )
    if key == "peanut" and old["status"] == "caution" and set(p.traces) & {"tree nuts", "nuts"}:
        return (
            "genuine uncertainty",
            "Nut trace tag alone does not establish peanut exposure. Preserve caution pending review.",
        )
    if key == "gluten" and "malt extract" in old["title"] and "wheat" not in old["title"]:
        return "requires external evidence", "Malt grain unspecified. Confirm the cereal with the producer."
    if key == "treenut" and any(w in text for w in ("pistacia integerrima", "almond flavour")):
        return (
            "requires external evidence",
            "Botanical prefix or flavour wording is insufficient. Establish the material used.",
        )
    if key == "treenut" and "nuts" in p.allergens:
        return "genuine uncertainty", "Generic nuts tag does not identify a nut type."
    if key == "sesame" and "sesamum" in text:
        return "missing vocabulary", "Botanical oil wording needs identity and derivative review."
    if key == "soy" and any(w in text for w in ("soy crisps", "soya powder", "from soyabean", "soy + wpc")):
        return "missing vocabulary", "Review the compound soy name or explicit source phrase."
    if old["status"] == "warn":
        return (
            "potential new false negative",
            "Legacy positive wording may be lost to damaged grouping, spelling or adjacent declarations. Verify against pack.",
        )
    return "unresolved", "Check source trace tags and precautionary clause boundaries."


def difference(p, a, key, old, new):
    diet = key in DIETS
    severity = {"warn": 2, "caution": 1, "unknown": 0}
    current = {"incompatible": 2, "contains": 2, "may_contain": 1, "none_declared": 0, "compatible": 0, "unknown": 0}
    downgrade = severity[old["status"]] > current[new.status]
    if (
        not downgrade
        and severity[old["status"]] == current[new.status]
        and new.status not in {"compatible", "none_declared"}
    ):
        return None
    category, reason = (
        classify(p, key, new, old, a)
        if downgrade
        else ("unresolved", "Additional or changed shadow finding. Verify before use.")
    )
    text = p.ingredients_text or ""
    matches = list(re.finditer(r"(?<![a-z])(?:" + PATTERNS.get(key, DIET_WORDS) + r")[a-z]*", text, re.IGNORECASE))
    spans = [[m.start(), m.end(), m[0]] for m in matches]
    if diet and "Carmine" in old["title"]:
        spans.extend([m.start(), m.end(), m[0]] for m in re.finditer(r"\b120\b", text))
    for o in a.ingredients.observations:
        if (diet and o.additive_id) or any(o.start <= m.start() < o.end for m in matches):
            spans.append([o.start, o.end, o.raw])
    direct = not diet and old["status"] == "warn" and downgrade
    return {
        "barcode": p.barcode,
        "name": p.name,
        "category": key,
        "legacy": old,
        "shadow": new.model_dump(
            exclude={
                "claims",
                "support",
                "direct",
                "declared",
                "facility",
                "traces",
                "negatives",
                "conflicts",
                "origin_uncertainty",
                "unresolved",
            }
        ),
        "downgrade": downgrade,
        "priority": "direct allergen" if direct else "other",
        "ingredients": p.ingredients_text,
        "allergens": p.allergens,
        "traces": p.traces,
        "labels": p.labels,
        "additives": p.additives,
        "candidate_spans": spans,
        "classification": category,
        "reason": reason,
        "impact": "A direct warning could be lost. Keep it visible."
        if direct
        else "Preserve existing caution or diet warning."
        if downgrade
        else "Potential change in interpretation.",
        "review": "pattern inspected, pending adjudication" if direct else "pending adjudication",
    }


def group_downgrades(rows, corrected):
    selected = [r for r in rows if r["downgrade"] and (not corrected or r["still_downgrade"])]
    summary = {
        "total": len(selected),
        "products": len({r["barcode"] for r in selected}),
        "direct": sum(r["priority"] == "direct allergen" for r in selected),
        "severity": Counter(r["legacy"]["status"] for r in selected),
        "assessment": Counter(r["after_status"] if corrected else r["shadow"]["status"] for r in selected),
    }
    for field in ("category", "cause", "impact", "review"):
        summary[field] = Counter(r[field] for r in selected)
    return summary


def generate(db, out):
    products = [
        Product.model_validate_json(r[0])
        for r in db.execute("SELECT data FROM products WHERE status!='sample' ORDER BY barcode")
    ]
    if len(products) != 922:
        raise ValueError("Expected 922 real records")
    legacy = mobile(db, products, details=True)
    unknown = {k: Counter() for k in DIETS}
    diagnostic = {k: Counter() for k in ("milk_protein", "lactose", "egg", "wheat", "gluten")}
    rows = []
    changes = []
    claim_products = set()
    additive_products = set()
    for p in products:
        history = tuple(events(db, p.barcode))
        a = assess(p, history)
        updated = review_assessment(p, history)
        after = updated.diets | updated.allergens
        for key, item in (a.diets | a.allergens).items():
            if item.status != after[key].status:
                changes.append(
                    {
                        "barcode": p.barcode,
                        "category": key,
                        "before": item.status,
                        "after": after[key].status,
                        "recovered": [
                            o.model_dump()
                            for o in updated.ingredients.observations
                            if o.rule == "explicit lactose in damaged list"
                        ],
                    }
                )
        if any(o.additive_status and o.origin in {"unknown", "multiple_possible"} for o in a.ingredients.observations):
            additive_products.add(p.barcode)
        for key, old in legacy[p.barcode].items():
            change = difference(p, a, key, old, (a.diets | a.allergens)[key])
            if change:
                change["after_status"] = after[key].status
                revised = difference(p, updated, key, old, after[key])
                change["still_downgrade"] = bool(revised and revised["downgrade"])
                change["cause"] = change["classification"]
                if key == "lactose" and change["classification"] == "requires external evidence":
                    change["cause"] = "taxonomy difference"
                if key == "peanut" and old["status"] == "caution" and set(p.traces) & {"tree nuts", "nuts"}:
                    change["cause"] = "taxonomy difference"
                if change["downgrade"] and not change["still_downgrade"]:
                    change["cause"] = "parser or declaration-boundary issue"
                    change["review"] = "explicit lactose span checked, corrected in shadow only"
                rows.append(change)
        for key, d in a.diets.items():
            if d.status != "unknown":
                continue
            u = unknown[key]
            u["total"] += 1
            claim = [a.signals[i] for i in d.claims if a.signals[i].identity != "non vegetarian"]
            reported = any(s.scope == "dietary" for s in claim)
            if reported:
                claim_products.add(p.barcode)
            verified = reported and any(
                e.scope == "dietary" and e.matches_record and e.verification == "verified" and not e.disputed
                for e in a.provenance
            )
            u["matching_source_claim"] += reported
            u["unverified_matching_claim"] += reported and not verified
            u["no_matching_source_claim"] += not reported
            u["missing_dietary_tag"] += not any(
                s.scope == "dietary" and s.identity in {*DIETS, "non vegetarian"} for s in a.signals
            )
            u["missing_list"] += a.missing_ingredients
            u["unresolved_identity"] += any(
                o.unresolved and not o.canonical_id and not o.additive_id for o in a.ingredients.observations
            )
            u["origin_gap"] += bool(d.origin_uncertainty)
            u["compound_or_bracket_gap"] += any(
                o.unresolved and (o.parent is not None or any(x in o.raw for x in "()[]{}"))
                for o in a.ingredients.observations
            )
            u["policy_limit"] += any("practice" in note for note in d.limitations)
            u["outside_vocabulary"] += any("vocabulary" in note for note in d.limitations)
            u["other_limitations"] += any(
                not any(x in note for x in ("practice", "vocabulary", "Ingredient list")) for note in d.limitations
            )
        for key, counts in diagnostic.items():
            x = a.allergens[key]
            if x.status == "contains":
                counts["contains"] += 1
                counts["both" if x.declared and x.direct else "direct_only" if x.direct else "declared_only"] += 1
                counts["nested"] += any(
                    a.ingredients.observations[a.signals[i].observation].parent is not None for i in x.direct
                )
                counts["record_tag"] += any(a.signals[i].scope == "allergens" for i in x.declared)
    down = [r for r in rows if r["downgrade"]]
    high = [r for r in down if r["priority"] == "direct allergen"]
    report = {
        "records": len(products),
        "differences": len(rows),
        "downgrades": len(down),
        "affected": len({r["barcode"] for r in down}),
        "by_category": Counter(r["category"] for r in down),
        "priority": Counter(r["category"] for r in high),
        "priority_reasons": Counter(r["classification"] for r in high),
        "diet_unknown": unknown,
        "taxonomy": diagnostic,
        "unknown_with_matching_claim_unique_products": len(claim_products),
        "uncertain_additive_source_products": len(additive_products),
        "groups": {POLICY: group_downgrades(rows, False), REVIEW_POLICY: group_downgrades(rows, True)},
        "status_changes": changes,
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / "phase-2c3-diagnostics.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8", newline="\n")
    with (out / "phase-2c3-warnings.jsonl").open("w", encoding="utf8", newline="\n") as file:
        for row in rows:
            print(json.dumps(row, ensure_ascii=False), file=file)
    print(report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("db", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    with closing(sqlite3.connect(args.db.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        generate(db, args.out)
