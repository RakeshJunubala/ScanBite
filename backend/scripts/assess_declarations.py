"""Local inspector and aggregate audit. Only public product data goes to the local mobile function."""

import argparse
import json
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.dietary_shadow import assess
from app.history import events
from app.models import Product
from app.repository import ProductRepository
from app.service import ProductService
from scripts.declaration_audit import audit, summarize

# Execute the actual installed mobile logic for every option. No saved profile or network.
COMPARE = """
const {profileAlerts}=require('./src/profile/alerts.ts');
const {ALLERGY_OPTIONS,DIET_OPTIONS}=require('./src/profile/types.ts');
const all={conditions:[],allergies:ALLERGY_OPTIONS.map(a=>a.id),diets:DIET_OPTIONS.map(d=>d.id)};
const rows=JSON.parse(require('fs').readFileSync(0,'utf8'));
if (process.argv.includes('validate')) {
  const {readReview}=require('./src/api/declarations.ts');
  for(const r of rows) if(!readReview(r)) throw Error('Review rejected for '+r.product.barcode);
}
const result={};
for(const {product,score,evidence} of rows){
  const details=process.argv.includes('details');
  result[product.barcode]=Object.fromEntries(profileAlerts(all,product,score,evidence).map(x=>[x.id,details ? x : x.status]));
}
process.stdout.write(JSON.stringify(result));
"""


def mobile(db, products, *, details=False):
    with closing(sqlite3.connect(":memory:")) as memory:
        db.backup(memory)
        repo = ProductRepository(":memory:")
        try:
            memory.backup(repo._conn)
            service = ProductService(repo)
            rows = [
                service.lookup(p.barcode).model_dump(mode="json", include={"product", "score", "evidence"})
                for p in products
            ]
        finally:
            repo._conn.close()
    data = subprocess.check_output(
        ["node", "--require", "tsx/cjs", "-e", COMPARE, "details" if details else "status"],
        input=json.dumps(rows).encode(),
        cwd=ROOT / "mobile",
    )
    return json.loads(data)


def generate(db, out):
    products = [Product.model_validate_json(r[0]) for r in db.execute("SELECT data FROM products ORDER BY barcode")]
    counts, gaps, register = audit(products)
    baseline = json.loads((ROOT / "docs/phase-2c1-impact.json").read_text(encoding="utf8"))
    if [r["barcode"] for r in register] != baseline["difference_barcodes"]["code_sets_differ"]:
        raise ValueError("Use the reviewed 930-product snapshot")
    rows = [(p, assess(p, tuple(events(db, p.barcode)))) for p in products]
    summary = summarize(rows, mobile(db, products))
    out.mkdir(parents=True, exist_ok=True)
    report = {
        "schema_version": "1.0.0",
        "policy": rows[0][1].policy_version,
        "vocabulary": rows[0][1].ingredients.vocabulary_version,
        "coverage": counts,
        "assessments": summary,
    }
    (out / "phase-2c2-impact.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8", newline="\n")
    for name, data in (("gaps", gaps), ("discrepancies", register)):
        with (out / f"phase-2c2-{name}.jsonl").open("w", encoding="utf8", newline="\n") as file:
            for row in data:
                print(json.dumps(row, ensure_ascii=False), file=file)
    print(counts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True)
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument("--barcode")
    choice.add_argument("--report-dir", type=Path)
    args = parser.parse_args()
    with closing(sqlite3.connect(args.db.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        if args.barcode:
            row = db.execute("SELECT data FROM products WHERE barcode=?", (args.barcode,)).fetchone()
            if not row:
                parser.error("Barcode absent")
            print(
                json.dumps(
                    assess(Product.model_validate_json(row[0]), tuple(events(db, args.barcode))).model_dump(), indent=2
                )
            )
        else:
            generate(db, args.report_dir)


if __name__ == "__main__":
    main()
