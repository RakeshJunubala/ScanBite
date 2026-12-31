"""Read-only Phase 2E verification and Phase 3 triage. Run after both replay scripts."""

import argparse
import csv
import hashlib
import json
import re
import sqlite3
from collections import defaultdict
from contextlib import closing
from pathlib import Path

from fastapi.testclient import TestClient

from app.comparability import classify
from app.models import DataStatus
from app.recommendations import questionable
from scripts.evidence_impact import impact
from scripts.rating_lab import POLICY, lab

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def preserve(conn, snapshot):
    counts = {"products": 930, "submissions": 127, "product_evidence_events": 666}
    for table, count in counts.items():
        db = "verified.db" if table == "product_evidence_events" else "baseline.db"
        path = ROOT / "outputs" / "phase2b2" / db
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as reference:
            sql = f"SELECT * FROM {table} ORDER BY rowid"
            rows = list(map(tuple, conn.execute(sql)))
            assert len(rows) == count and rows == reference.execute(sql).fetchall(), table
    with (DOCS / "phase-2b1-impact.csv").open(encoding="utf8") as source:
        expected = {tuple(r[:-1]): int(r[-1]) for r in list(csv.reader(source))[1:]}
    assert len(expected) == 142 and dict(impact(snapshot)) == expected
    return {**counts, "eligibility_cells": len(expected)}


def review(snapshot: Path, replay: Path):
    reports = {}
    for suffix in [
        "2b4b-comparison.jsonl",
        "2d-results.jsonl",
        "2d-impact.json",
        "2d-examples.json",
        "2d-inspection.json",
    ]:
        name = "phase-" + suffix
        reports[name] = digest(replay / name)
        assert reports[name] == digest(DOCS / name), name

    files = [
        "backend/data/products.db",
        "backend/data/catalogue.json",
        "outputs/phase1c-20261212T145337004139Z/products.smoke.db",
        "outputs/phase1c-20261212T145337004139Z/smoke-test-report.json",
    ]
    hashes = {name: digest(ROOT / name) for name in files}
    previous = (DOCS / "phase-2d-review.md").read_text(encoding="utf8")
    assert all(value in previous for value in hashes.values())
    queue = defaultdict(list)
    highs = 0
    with TestClient(lab(snapshot, POLICY)) as client:
        service = client.app.state.service
        conn = service.repo._conn
        assert conn.execute("pragma integrity_check").fetchone()[0] == "ok"
        assert not conn.execute("pragma foreign_key_check").fetchall()
        matched = preserve(conn, snapshot)
        for row in conn.execute("select barcode, score from products order by barcode").fetchall():
            code = row["barcode"]
            r = service.lookup(code)
            p = r.product
            e = r.evidence
            highs += sum(n.kind == "negative" and n.level == "high" for n in r.score.nutrients)
            if p.status is DataStatus.sample:
                continue
            kind = classify(p)
            flags = {
                "salt_with_zero_sodium": p.nutriments.sodium_mg == 0
                and re.search(r"\bsalt\b", p.ingredients_text or "", re.IGNORECASE),
                "eligible_comparison_hold": r.score.score is not None and questionable(r),
                "missing_or_unusable_core": e.missing_core,
                "missing_ingredients": not (p.ingredients_text or "").strip(),
                "unknown_additive": e.unknown_additive_codes,
                "origin_uncertain": e.unresolved_additive_origins,
                "inferred_dry": kind and kind.basis.endswith("dry"),
                "unclassified_preparation": not kind
                and p.category in {"pasta", "breakfast-cereals", "instant-noodles"},
                "conflict": e.history and e.history.conflict_status == "unresolved",
            }
            for flag, value in flags.items():
                if value:
                    queue[flag].append(code)
    assert highs == 861
    warnings = [
        json.loads(line) for line in (DOCS / "phase-2b4a-warnings.jsonl").read_text(encoding="utf8").splitlines()
    ]
    queue["declaration_review"] = sorted(
        {w["barcode"] for w in warnings if w["population"] == "real" and w["legacy"] != w["after"]}
    )
    queue["matching_groups"] = json.loads((DOCS / "phase-2d-impact.json").read_text())["matching_groups"]
    print(
        json.dumps(
            {
                "preserved": hashes,
                "matched_rows": matched,
                "replay": reports,
                "high_facts": highs,
                "counts": {k: len(v) for k, v in queue.items()},
                "queues": queue,
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("replay", type=Path)
    args = parser.parse_args()
    review(args.snapshot, args.replay)
