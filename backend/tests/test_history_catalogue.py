"""Exercise the public fixture in CI and an explicitly supplied private copy locally."""

import json
import os
import sqlite3
from collections import Counter
from contextlib import closing
from pathlib import Path

import pytest

from app.history import installed
from app.repository import ProductRepository
from app.service import ProductService
from scripts.catalogue_snapshot import restore_catalogue
from scripts.evidence_history import copy_database, manifests, readonly, report, upgrade


def snapshot(db):
    return [db.execute(f"SELECT * FROM {table} ORDER BY 1").fetchall() for table in ("products", "submissions")]


def test_history_migration(tmp_path):
    index = manifests()
    source = tmp_path / "baseline.db"
    if path := os.getenv("SCANBITE_TEST_ISOLATED_COPY"):
        copy_database(Path(path), source)
    else:
        restore_catalogue(Path(__file__).resolve().parents[1] / "data" / "catalogue.json", source)
        repo = ProductRepository(str(source))
        # Public snapshots exclude submissions. Exercise the same matching rules with fixture rows.
        for (batch, code), item in index.items():
            repo.record_submission(
                code,
                source="online product enrichment" if "changes" in item else "online store research",
                notes=json.dumps({"batch_id": batch, "evidence": item["evidence"]}),
                submitted_by="fixture@example.test",
            )
        repo._conn.close()
    before = source.read_bytes()
    with closing(readonly(source)) as db:
        rows = snapshot(db)
        assert [len(r) for r in rows] == [930, 127]
        assert not installed(db)
    broken = tmp_path / "failure.db"
    copy_database(source, broken)

    with closing(sqlite3.connect(broken)) as db:
        incomplete = index.copy()
        del incomplete[next(k for k in index if k[1] == rows[1][-1][1])]
        with pytest.raises(ValueError, match="manifest"):
            upgrade(db, incomplete)
        assert not installed(db) and snapshot(db) == rows
    target = tmp_path / "history.db"
    copy_database(source, target, apply=True)
    assert before == source.read_bytes()
    with closing(sqlite3.connect(target)) as db:
        all_events = db.execute("SELECT * FROM product_evidence_events ORDER BY event_id").fetchall()
        assert len(all_events) == 666
        assert upgrade(db, index) == 0
        assert db.execute("SELECT * FROM product_evidence_events ORDER BY event_id").fetchall() == all_events
        assert snapshot(db) == rows
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        assert "evidence_scope" in str(
            db.execute(
                "EXPLAIN QUERY PLAN SELECT * FROM product_evidence_events WHERE barcode=?", ("8901058000269",)
            ).fetchall()
        )
        stats = report(db)
        assert stats["documented_retrieval"] == 127 and stats["unknown_retrieval_real"] == 795
        assert stats["verified_history"] == 0
        assert (
            db.execute(
                "SELECT count(distinct barcode) FROM product_evidence_events WHERE initial_retrieval"
            ).fetchone()[0]
            == 28
        )
        assert {k: v["products"] for k, v in stats["sources"].items()} == {
            "off": 99,
            "manufacturer": 14,
            "retailer": 14,
        }

    original = ProductService(ProductRepository(str(source)))
    upgraded = ProductService(ProductRepository(str(target)))
    counts = Counter()
    dated = 0
    for row in rows[0]:
        old = original.lookup(row[0])
        new = upgraded.lookup(row[0])
        assert new.model_dump(exclude={"evidence"}) == old.model_dump(exclude={"evidence"})
        assert new.score.score == row[5] and new.score.method_version == "0.2.1-draft"
        h = new.evidence.history
        assert h.label_reviewed_at is None and not h.conflicts
        if new.product.status == "sample":
            assert not h.observations and new.assessment.composite_eligible
            counts["demo"] += 1
        else:
            counts[new.assessment.state] += 1
            dated += int(h.latest_retrieved_at is not None)
    assert counts == {"demo": 8, "eligible": 532, "provisional_nutrition": 115, "partial_nutrition": 88, "unknown": 187}
    assert dated == 127
    original.repo._conn.close()
    upgraded.repo._conn.close()
