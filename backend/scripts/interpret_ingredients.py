"""Local JSON inspector and read-only comparison with legacy text matching."""

import argparse
import json
import sqlite3
import sys
from collections import Counter
from contextlib import closing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.history import events
from app.ingredient_interpretation import SCHEMA_VERSION, Interpretation, interpret
from app.ingredient_vocabulary import VERSION
from app.models import Product
from app.scoring.additives import extract_codes, merge_codes
from app.scoring.ingredients import ADDED_SUGARS, analyse


def inspect_product(db, product: Product) -> Interpretation:
    # Link only an exact, unique active observation. Do not export private notes or URLs.
    history = events(db, product.barcode)
    retired = {e.supersedes for e in history}
    matches = [
        e.event_id
        for e in history
        if e.event_type == "observation"
        and e.scope == "ingredients"
        and e.payload == product.ingredients_text
        and e.event_id not in retired
    ]
    return interpret(product.ingredients_text, evidence_reference=str(matches[0]) if len(matches) == 1 else None)


def impact(db):
    counts = {}
    reasons = Counter()
    differences = {}

    def tally(metric, group, n=1):
        bucket = counts.setdefault(metric, {"real": 0, "demo": 0, "total": 0})
        bucket[group] += n
        bucket["total"] += n

    for code, data in db.execute("SELECT barcode,data FROM products ORDER BY barcode"):
        product = Product.model_validate_json(data)
        group = "demo" if product.status == "sample" else "real"
        result = inspect_product(db, product)
        obs = result.observations
        text = result.original_text
        tally("products", group)
        tally("available_text" if (text or "").strip() else "missing_text", group)
        tally("exact_evidence_reference", group, int(bool(result.evidence_reference)))
        tally("observations", group, len(obs))
        for o in obs:
            if o.unresolved:
                reasons[o.rule] += 1
        # Count structural parents separately from additive wrappers.
        parents = {o.parent for o in obs if o.parent is not None}
        metrics = {
            "unresolved": [o for o in obs if o.unresolved],
            "recognized_codes": [o for o in obs if o.additive_status == "recognized"],
            "unresolved_codes": [o for o in obs if o.additive_status == "unresolved"],
            "compound_parents": [obs[i] for i in parents if obs[i].rule != "additive role"],
            "quantities": [o for o in obs if o.quantity],
            "uncertain_basis": [o for o in obs if o.quantity and o.quantity.basis == "unknown"],
            "multiple_possible_origins": [o for o in obs if o.origin == "multiple_possible"],
            "unknown_origins": [o for o in obs if o.origin == "unknown"],
            "ambiguous_names": [o for o in obs if o.rule == "ambiguous name"],
            "non_hydrogenated": [o for o in obs if o.processing == "non_hydrogenated"],
        }
        for ctx in ("negated", "dietary_claim", "processing_claim", "contains", "may_contain", "cross_contact"):
            metrics[ctx] = [o for o in obs if o.context == ctx]
        for metric, items in metrics.items():
            tally(metric, group, len(items))
            tally(metric + "_products", group, int(bool(items)))

        legacy = set(extract_codes(text))
        shadow = {o.additive_id for o in obs if o.additive_id}
        signals = analyse(text, merge_codes(product.additives, sorted(legacy)))
        positive = [o for o in obs if o.context in {"direct", "compound", "processing_claim"}]
        sugar = any(
            o.canonical_id
            and (
                o.normalized in ADDED_SUGARS
                or o.canonical_id in {"cane_sugar", "added_sugar", "refined_sugar", "sugar_syrup", "invert_sugar_syrup"}
            )
            for o in positive
        )
        hydrogenated = any(
            o.processing in {"hydrogenated", "partially_hydrogenated"} or o.canonical_id == "vanaspati"
            for o in positive
        )
        checks = {
            "code_sets_differ": legacy != shadow,
            "legacy_only_codes": bool(legacy - shadow),
            "shadow_only_codes": bool(shadow - legacy),
            "legacy_only_sugar_signal": signals.added_sugar_any and not sugar,
            "shadow_only_sugar_signal": sugar and not signals.added_sugar_any,
            "hydrogenation_differs": signals.hydrogenated_fat != hydrogenated,
        }
        for metric, different in checks.items():
            tally(metric, group, int(different))
            if different:
                differences.setdefault(metric, []).append(code)
    return {
        "schema_version": SCHEMA_VERSION,
        "vocabulary_version": VERSION,
        "counts": counts,
        "unresolved_reasons": dict(sorted(reasons.items())),
        "difference_barcodes": differences,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sources = parser.add_mutually_exclusive_group(required=True)
    sources.add_argument("--text")
    sources.add_argument("--db", type=Path)
    parser.add_argument("--barcode")
    args = parser.parse_args()
    if args.db:
        with closing(sqlite3.connect(args.db.resolve().as_uri() + "?mode=ro", uri=True)) as db:
            db.execute("BEGIN")
            if args.barcode:
                row = db.execute("SELECT data FROM products WHERE barcode=?", (args.barcode,)).fetchone()
                if not row:
                    parser.error("Barcode absent from snapshot")
                result = inspect_product(db, Product.model_validate_json(row[0])).model_dump(mode="json")
            else:
                result = impact(db)
    else:
        if args.barcode:
            parser.error("--barcode requires --db")
        result = interpret(args.text).model_dump(mode="json")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
