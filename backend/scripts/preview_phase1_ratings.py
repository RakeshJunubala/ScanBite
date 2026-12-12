"""Read-only rating-impact report. No apply/rescore mode; production remains unchanged."""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.models import Product
from app.scoring import METHOD_VERSION, score_product


def preview(db: Path) -> dict:
    changes = []
    scanned = 0
    with closing(sqlite3.connect(f"file:{db.resolve().as_posix()}?mode=ro", uri=True)) as conn:
        conn.execute("PRAGMA query_only=ON")
        for barcode, data, stored in conn.execute("SELECT barcode,data,score FROM products ORDER BY barcode"):
            scanned += 1
            product = Product.model_validate_json(data)
            current = score_product(product)
            corrected = score_product(product, corrected_hydrogenation=True)
            old_flag = any(f.key == "hydrogenated_fat" for f in current.processing)
            new_flag = any(f.key == "hydrogenated_fat" for f in corrected.processing)
            if stored != corrected.score or old_flag != new_flag:
                changes.append({"barcode": barcode, "name": product.name, "quantity": product.quantity,
                                "stored_score": stored, "current_default_score": current.score,
                                "proposed_score": corrected.score, "current_verdict": current.verdict.value,
                                "proposed_verdict": corrected.verdict.value,
                                "old_hydrogenated_flag": old_flag, "proposed_hydrogenated_flag": new_flag})
    return {"products_scanned": scanned, "current_method_version": METHOD_VERSION,
            "corrected_rule_default_enabled": False, "catalogue_updated": False,
            "affected_products": changes,
            "approval_required": "Activate corrected parser, align scoring method and stored scores, then refresh snapshot."}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=Path(__file__).resolve().parents[1] / "data/products.db")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    if args.report and args.report.resolve() == args.db.resolve():
        raise ValueError("Report must not replace the database")
    output = json.dumps(preview(args.db), ensure_ascii=False, indent=2) + "\n"
    if args.report:
        args.report.write_text(output, encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
