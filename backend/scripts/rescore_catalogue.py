"""Guarded scoring-version transition. Dry-run first; apply only an exact approved impact."""
from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import sys
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.models import Product
from app.scoring import METHOD_VERSION, score_product


def plan(conn: sqlite3.Connection) -> dict:
    rows = conn.execute("SELECT barcode,data,score,score_method_version FROM products ORDER BY barcode").fetchall()
    changes = []
    for code, data, old, _ in rows:
        new = score_product(Product.model_validate_json(data)).score
        if old != new:
            changes.append({"barcode": code, "before": old, "after": new})
    return {"target_version": METHOD_VERSION, "product_count": len(rows),
            "input_sha256": hashlib.sha256(json.dumps(rows, ensure_ascii=False).encode()).hexdigest(),
            "source_versions": sorted({r[3] or "" for r in rows}), "changes": changes}


def run(db: Path, approval: dict, *, apply: bool = False) -> dict:
    with closing(sqlite3.connect(f"file:{db.resolve().as_posix()}?mode=rw", uri=True)) as conn:
        conn.execute("BEGIN IMMEDIATE" if apply else "BEGIN")
        try:
            current = plan(conn)
            if (current["source_versions"] == [METHOD_VERSION] and not current["changes"]
                    and approval["target_version"] == METHOD_VERSION
                    and approval["product_count"] == current["product_count"]):
                return {"applied": False, "already_current": True, "plan": current}
            if current != approval:
                raise ValueError("Impact differs from approval; stop and review before any writes")
            backup = None
            if apply:
                stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S-%f")
                backup = db.with_name(f"{db.stem}.backup-{stamp}.db")
                with (
                    closing(sqlite3.connect(f"file:{db.resolve().as_posix()}?mode=ro", uri=True)) as src,
                    closing(sqlite3.connect(backup)) as dest,
                ):
                    src.backup(dest)
                updates = [(score_product(Product.model_validate_json(data)).score, METHOD_VERSION, code)
                           for code, data in conn.execute("SELECT barcode,data FROM products")]
                conn.executemany("UPDATE products SET score=?,score_method_version=? WHERE barcode=?", updates)
                # Validate the complete transaction before publishing it.
                after = plan(conn)
                if after["changes"] or after["source_versions"] != [METHOD_VERSION]:
                    raise ValueError("Post-update scores or versions disagree with the engine")
                if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                    raise ValueError("SQLite integrity check failed")
                conn.commit()
            return {"applied": apply, "backup": str(backup) if backup else None, "plan": current}
        finally:
            if conn.in_transaction:
                conn.rollback()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=Path(__file__).resolve().parents[1] / "data/products.db")
    parser.add_argument("--approval", type=Path)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    if args.report and args.report.resolve() == args.db.resolve():
        raise ValueError("Report must not overwrite database")
    if args.approval:
        result = run(args.db, json.loads(args.approval.read_text(encoding="utf-8")), apply=args.apply)
    else:
        if args.apply:
            parser.error("--apply requires an approved --approval manifest")
        with closing(sqlite3.connect(f"file:{args.db.resolve().as_posix()}?mode=ro", uri=True)) as conn:
            result = plan(conn)
    output = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
    if args.report:
        args.report.write_text(output, encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
