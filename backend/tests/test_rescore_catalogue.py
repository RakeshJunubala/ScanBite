import copy
import sqlite3
from contextlib import closing

import pytest

from app.models import Product
from app.repository import SCHEMA
from app.scoring import METHOD_VERSION, score_product
from scripts.rescore_catalogue import plan, run


@pytest.fixture
def transition(tmp_path):
    path = tmp_path / "products.db"
    p = Product(barcode="8900000000012", name="Fixture", ingredients_text="non-hydrogenated oil",
                nutriments={"energy_kcal": 350, "sugars_g": 3, "saturated_fat_g": 2, "sodium_mg": 300})
    with closing(sqlite3.connect(path)) as conn:
        conn.executescript(SCHEMA)
        with conn:
            conn.execute("INSERT INTO products (barcode,name,status,score,score_method_version,data) VALUES (?,?,?,?,?,?)",
                         (p.barcode, p.name, p.status.value, score_product(p).score - 1, "old", p.model_dump_json()))
        approval = plan(conn)
    return path, approval


def test_dry_run_backup_atomic_apply_and_idempotent_repeat(transition):
    path, approval = transition
    before = path.read_bytes()
    assert not run(path, approval)["applied"]
    assert path.read_bytes() == before
    result = run(path, approval, apply=True)
    with closing(sqlite3.connect(result["backup"])) as backup, closing(sqlite3.connect(path)) as after:
        assert backup.execute("SELECT score_method_version FROM products").fetchone()[0] == "old"
        assert after.execute("SELECT score_method_version FROM products").fetchone()[0] == METHOD_VERSION
        assert backup.execute("SELECT data FROM products").fetchone() == after.execute("SELECT data FROM products").fetchone()
    assert run(path, approval, apply=True)["already_current"]


@pytest.mark.parametrize("mutation", ["score", "data", "count", "version"])
def test_unapproved_change_is_rejected_before_backup_or_writes(transition, mutation):
    path, approval = transition
    changed = copy.deepcopy(approval)
    if mutation == "score":
        changed["changes"][0]["after"] += 1
    elif mutation == "data":
        changed["input_sha256"] = "stale"
    elif mutation == "count":
        changed["product_count"] += 1
    else:
        changed["target_version"] = "other"
    before = path.read_bytes()
    with pytest.raises(ValueError, match="differs"):
        run(path, changed, apply=True)
    assert path.read_bytes() == before
    assert not list(path.parent.glob("*.backup-*.db"))


def test_sql_failure_rolls_back_entire_transition(transition):
    path, approval = transition
    with closing(sqlite3.connect(path)) as conn:
        conn.executescript("CREATE TRIGGER fail_update BEFORE UPDATE ON products BEGIN SELECT RAISE(ABORT,'fixture'); END;")
    with pytest.raises(sqlite3.IntegrityError):
        run(path, approval, apply=True)
    with closing(sqlite3.connect(path)) as conn:
        assert plan(conn) == approval
