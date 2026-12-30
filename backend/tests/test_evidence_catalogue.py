"""Lock the reviewed Phase 1 baseline using only a temporary restored database."""

import hashlib
import json
from collections import Counter
from pathlib import Path

from app.repository import ProductRepository
from app.service import ProductService
from scripts.catalogue_snapshot import restore_catalogue
from scripts.evidence_impact import impact

# Canonical legacy lookup payloads captured at commit 1f66b3c, ordered by barcode.
LEGACY_DIGEST = "0be87c0877ad6e785e9202ff114dfc28188501f63daceee505e899822bef4217"


def test_reviewed_catalogue(tmp_path):
    snapshot = Path(__file__).resolve().parents[1] / "data" / "catalogue.json"
    before = snapshot.read_bytes()
    db = tmp_path / "shadow.db"
    restore_catalogue(snapshot, db)
    original = db.read_bytes()
    counts = impact(db)
    assert db.read_bytes() == original
    assert snapshot.read_bytes() == before
    populations, states = Counter(), Counter()
    rated = losing = 0
    for (group, category, grade, state), count in counts.items():
        populations[group] += count
        states[group, state] += count
        if group == "real" and grade != "unknown":
            rated += count
            if state != "eligible":
                losing += count
    assert populations == {"real": 922, "demo": 8}
    assert states == {
        ("real", "eligible"): 532,
        ("real", "provisional_nutrition"): 115,
        ("real", "partial_nutrition"): 88,
        ("real", "unknown"): 187,
        ("demo", "eligible"): 8,
    }
    assert (rated, losing) == (735, 203)

    repo = ProductRepository(str(db))
    service = ProductService(repo)
    with repo._tx() as cur:
        codes = cur.execute("SELECT barcode FROM products ORDER BY barcode").fetchall()
    legacy = [service.lookup(code).model_dump(mode="json", include={"product", "score", "rank"}) for (code,) in codes]
    assert len(legacy) == 930
    # Check every authorized wording change before reconstructing the old digest.
    path = snapshot.parents[2] / "docs/phase-2b4a-explanations.json"
    changes = {r["barcode"]: r for r in json.loads(path.read_text(encoding="utf8"))}
    assert len(changes) == 88
    assert sum("Low in" in r["before"] for r in changes.values()) == 6
    for row in legacy:
        if change := changes.pop(row["product"]["barcode"], None):
            score = row["score"]
            assert score["reason"] == change["after"]
            assert score["missing"] == change["missing"]
            score["reason"] = change["before"]
    assert not changes
    assert hashlib.sha256(json.dumps(legacy, sort_keys=True).encode()).hexdigest() == LEGACY_DIGEST
