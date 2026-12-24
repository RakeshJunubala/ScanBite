"""Print a read-only CSV cross-tab from an isolated SQLite snapshot."""

import argparse
import csv
import sqlite3
import sys
from collections import Counter
from contextlib import closing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.models import DataStatus
from app.repository import ProductRepository
from app.scoring import METHOD_VERSION
from app.service import ProductService


def impact(path: Path) -> Counter:
    counts = Counter()
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as source:
        if source.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ValueError("Failed SQLite integrity check")
        repo = ProductRepository(":memory:")
        with closing(repo._conn) as db:
            source.backup(db)
            db.execute("PRAGMA query_only=ON")
            service = ProductService(repo)
            for code, score, version in db.execute("SELECT barcode, score, score_method_version FROM products"):
                result = service.lookup(code)
                if version != METHOD_VERSION or result.score.score != score:
                    raise ValueError(f"Score mismatch for {code}")
                product = result.product
                group = "demo" if product.status is DataStatus.sample else "real"
                counts[
                    group, product.category or "(uncategorised)", result.score.verdict.value, result.assessment.state
                ] += 1
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    counts = impact(parser.parse_args().snapshot)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["population", "category", "existing_verdict", "shadow_state", "products"])
    for key, count in sorted(counts.items()):
        writer.writerow([*key, count])
