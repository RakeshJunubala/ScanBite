"""Build a new migrated copy, or report on one without changing its contents."""

import argparse
import json
import os
import sqlite3
import sys
import tempfile
from contextlib import closing
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import Settings
from app.history import SCHEMA, Event, append, events, fields, installed, migrate, project

MANIFESTS = Path(__file__).resolve().parents[1] / "data" / "enrichments"


def manifests(directory=MANIFESTS):
    index = {}
    for file in sorted(directory.glob("*.json")):
        batch = json.loads(file.read_text(encoding="utf8"))
        for item in batch["entries"]:
            key = (batch["batch_id"], item.get("barcode") or item["product"]["barcode"])
            if key in index:
                raise ValueError("Duplicate manifest entry")
            index[key] = item
    return index


def observations(code, batch, item):
    evidence = item["evidence"]
    links = {s["kind"]: s["url"] for s in evidence.get("sources", [])}
    if "changes" in item:
        source = "off"
        url = evidence["source_url"]
        data = {"barcode": code, **item["changes"]}
    else:
        if evidence["declared_barcode"] != code:
            raise ValueError("Barcode mismatch")
        key = (
            "retailer_indexed_listing"
            if "retailer_indexed_listing" in links
            else "manufacturer_label_images_and_public_product_json"
        )
        source = "retailer" if key == "retailer_indexed_listing" else "manufacturer"
        url = links[key]
        data = item["product"]
    revision = evidence.get("source_revision")
    for scope, value in fields(data).items():
        ref = f"{batch}/{code}/{scope}"
        specific = {
            "barcode": "barcode_source_url",
            "nutrition": "nutrition_image_url",
            "ingredients": "ingredients_image_url",
        }.get(scope)
        yield Event(
            event_id=uuid5(NAMESPACE_URL, "scanbite/history/" + ref),
            barcode=code,
            scope=scope,
            event_type="observation",
            payload=value,
            evidence_ref=ref,
            source_type=source,
            source_url=links.get(specific) or evidence.get(specific) or url,
            source_revision=str(revision) if revision is not None else None,
            retrieved_at=evidence.get("retrieved_at"),
            initial_retrieval="product" in item and bool(evidence.get("retrieved_at")),
        )


def backfill(db, index):
    added = 0
    rows = db.execute("""SELECT s.barcode,s.notes FROM submissions s JOIN products p ON p.barcode=s.barcode
        WHERE p.status!='sample' AND s.source IN ('online product enrichment','online store research')
        ORDER BY s.id""")
    for code, notes in rows:
        record = json.loads(notes)
        batch = record["batch_id"]
        item = index.get((batch, code))
        if not item or item["evidence"] != record["evidence"]:
            raise ValueError(f"Missing or inconsistent manifest for {code}")
        existing = {e.event_id: e for e in events(db, code)}
        for event in observations(code, batch, item):
            if event.event_id in existing:
                if existing[event.event_id] != event:
                    raise ValueError("Changed historical evidence requires explicit correction")
                continue
            append(db, event)
            added += 1
    return added


def upgrade(db, index):
    with db:
        db.execute("BEGIN IMMEDIATE")
        migrate(db)
        added = backfill(db, index)
        if [row[0] for row in db.execute("PRAGMA integrity_check")] != ["ok"] or db.execute(
            "PRAGMA foreign_key_check"
        ).fetchone():
            raise ValueError("Integrity check failed")
    return added


def readonly(path):
    return sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)


def copy_database(source: Path, destination: Path, *, apply=False):
    """Default is a full private backup. Never overwrite an existing path."""
    if destination.exists():
        raise FileExistsError(destination)
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        path = Path(tmp) / "copy.db"
        with closing(readonly(source)) as original, closing(sqlite3.connect(path)) as db:
            original.backup(db)
            if apply:
                upgrade(db, manifests())
            if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise ValueError("Bad copy")
        os.link(path, destination)


def public_export(db, days=180):
    if not installed(db):
        raise ValueError("Missing evidence migration")
    # This sidecar contains only projections, never private events or product columns.
    return {
        "format_version": 1,
        "schema_version": SCHEMA,
        "review_days": days,
        "products": {
            code: project(events(db, code), days).model_dump(mode="json")
            for (code,) in db.execute("SELECT barcode FROM products WHERE status!='sample' ORDER BY barcode")
        },
    }


def report(db):
    if not installed(db):
        raise ValueError("Missing evidence migration")
    totals = dict(db.execute("SELECT status,count(*) FROM products GROUP BY status"))
    counts = {}
    for source, products, number in db.execute("""SELECT source_type,count(distinct barcode),count(*)
        FROM product_evidence_events GROUP BY source_type"""):
        counts[source] = {"products": products, "events": number}
    dated, verified, total = db.execute("""SELECT count(distinct CASE WHEN retrieved_at IS NOT NULL THEN barcode END),
        count(distinct CASE WHEN verification='verified' THEN barcode END),count(*) FROM product_evidence_events""").fetchone()
    return {
        "populations": totals,
        "submissions": db.execute("SELECT count(*) FROM submissions").fetchone()[0],
        "events": total,
        "sources": counts,
        "scope_counts": dict(db.execute("SELECT scope,count(*) FROM product_evidence_events GROUP BY scope")),
        "original_retrieval_products": db.execute(
            "SELECT count(distinct barcode) FROM product_evidence_events WHERE initial_retrieval"
        ).fetchone()[0],
        "documented_retrieval": dated,
        "verified_history": verified,
        "unknown_retrieval_real": sum(v for k, v in totals.items() if k != "sample") - dated,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["backup", "migrate-copy", "report", "export"])
    parser.add_argument("source", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.action in ("backup", "migrate-copy"):
        if not args.out:
            parser.error("Supply a new --out database path")
        copy_database(args.source, args.out, apply=args.action == "migrate-copy")
    else:
        with closing(readonly(args.source)) as db:
            db.execute("BEGIN")
            result = report(db) if args.action == "report" else public_export(db, Settings().review_days)
            if args.out:
                with args.out.open("x", encoding="utf8") as output:
                    json.dump(result, output, indent=2)
            else:
                print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
