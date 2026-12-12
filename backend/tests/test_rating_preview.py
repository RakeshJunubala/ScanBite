import hashlib
import sqlite3
from contextlib import closing

import pytest

from app.models import Product
from app.repository import SCHEMA
from app.scoring import score_product
from scripts.preview_phase1_ratings import preview


def test_preview_identifies_changes_without_updating_data_or_default_scores(tmp_path):
    db = tmp_path / "catalogue.db"
    p = Product(barcode="8900000000012", name="Fixture", quantity="80 g",
                ingredients_text="Wheat flour, non-hydrogenated oil, sugar.",
                nutriments={"energy_kcal": 400, "sugars_g": 10, "saturated_fat_g": 2, "sodium_mg": 200})
    old = score_product(p).score
    with closing(sqlite3.connect(db)) as conn:
        conn.executescript(SCHEMA)
        with conn:
            conn.execute("INSERT INTO products (barcode,name,status,score,data) VALUES (?,?,?,?,?)",
                         (p.barcode, p.name, p.status.value, old, p.model_dump_json()))
    before = hashlib.sha256(db.read_bytes()).hexdigest()
    report = preview(db)
    assert report["products_scanned"] == 1
    assert report["catalogue_updated"] is False
    change = report["affected_products"][0]
    assert change["proposed_score"] > change["stored_score"] == old
    assert change["old_hydrogenated_flag"] is True
    assert change["proposed_hydrogenated_flag"] is False
    assert hashlib.sha256(db.read_bytes()).hexdigest() == before
    assert score_product(p).score == old


def test_preview_does_not_create_a_missing_database(tmp_path):
    path = tmp_path / "missing.db"
    with pytest.raises(sqlite3.OperationalError):
        preview(path)
    assert not path.exists()
