"""Rehearse the opt-in endpoint locally on a disposable catalogue. No live source."""

import argparse
import hashlib
import json
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path
from statistics import median
from time import perf_counter_ns

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.config import Settings
from app.declaration_review import with_review
from app.dietary_shadow import assess
from app.main import create_app
from app.repository import ProductRepository
from app.service import ProductService, is_valid_barcode
from scripts.assess_declarations import COMPARE, mobile

SAMPLES = {
    "8901262150088",
    "8906131685029",
    "8904071700024",
    "8901063338593",
    "8904335604150",
    "8901058000269",
    "8901063014145",
    "8901491003124",
}


def verify(db, out):
    repo = ProductRepository(":memory:")
    db.backup(repo._conn)
    service = ProductService(repo)
    codes = [code for (code,) in db.execute("SELECT barcode FROM products ORDER BY barcode")]
    assert len(codes) == 930
    samples = {}
    measurements = {}
    rows = []
    products = []
    http = 0
    changed = []
    with (
        closing(repo._conn),
        TestClient(create_app(Settings(off_enabled=False, seed_samples=False), service)) as client,
    ):
        for code in codes:
            base = service.lookup(code)
            products.append(base.product)
            history = repo.history(code) or []
            if is_valid_barcode(code):
                url = "/v1/products/" + code
                plain = client.get(url)
                response = client.get(url + "?review=true")
                assert plain.status_code == response.status_code == 200
                assert plain.json() == base.model_dump(mode="json")
                data = response.json()
                http += 1
            else:
                # Stored records without a valid check digit cannot enter the public route.
                data = with_review(base, history).model_dump(mode="json")
            assert {k: v for k, v in data.items() if k != "declaration_review"} == base.model_dump(mode="json")
            review = data["declaration_review"]
            previous = assess(base.product, tuple(history))
            for key, item in (previous.allergens | previous.diets).items():
                if (review["allergens"] | review["diets"])[key]["status"] != item.status:
                    changed.append([code, key])
            rows.append(data)
            if code in SAMPLES:
                assert is_valid_barcode(code)
                samples[code] = data
                times = []
                for _ in range(105):
                    start = perf_counter_ns()
                    with_review(base, repo.history(code) or [])
                    times.append((perf_counter_ns() - start) / 1e6)
                measurements[code] = {
                    "plain_bytes": len(plain.content),
                    "review_bytes": len(response.content),
                    "median_ms": round(median(times[5:]), 3),
                    "p95_ms": round(sorted(times[5:])[94], 3),
                }
    assert changed == [["8901063014145", "lactose"], ["8901491003124", "lactose"]]
    assert samples.keys() == SAMPLES
    before = mobile(db, products, details=True)
    after = json.loads(
        subprocess.check_output(
            ["node", "--require", "tsx/cjs", "-e", COMPARE, "details", "validate"],
            cwd=ROOT / "mobile",
            input=json.dumps(rows).encode(),
        )
    )
    assert before == after and len(after) == 930
    digest = hashlib.sha256(json.dumps(before, sort_keys=True).encode()).hexdigest()
    result = {
        "decoded": len(rows),
        "public_requests_paired": http,
        "projection_only": len(rows) - http,
        "full_alert_sha256": digest,
        "status_changes": changed,
        "measurements": measurements,
    }
    out.mkdir(parents=True, exist_ok=True)
    for suffix, value in (("examples", samples), ("verification", result)):
        (out / f"phase-2c3-{suffix}.json").write_text(json.dumps(value, indent=2) + "\n", encoding="utf8", newline="\n")
    print(result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("db", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    with closing(sqlite3.connect(args.db.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        verify(db, args.out)
