"""Shadow-only language and preservation tests."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.ingredient_interpretation import Interpretation, interpret
from app.main import create_app
from app.repository import ProductRepository
from app.service import ProductService
from scripts.catalogue_snapshot import restore_catalogue
from scripts.interpret_ingredients import impact, inspect_product


def test_reference_requires_one_active_exact_ingredient_event(monkeypatch):
    history = []
    monkeypatch.setattr("scripts.interpret_ingredients.events", lambda db, barcode: history)
    product = SimpleNamespace(barcode="synthetic", ingredients_text="Milk")

    def event(key, payload="Milk", scope="ingredients", supersedes=None):
        return SimpleNamespace(
            event_id=key, event_type="observation", scope=scope, payload=payload, supersedes=supersedes
        )

    history.extend([event("a", "milk"), event("b", scope="allergens")])
    assert inspect_product(None, product).evidence_reference is None
    history.extend([event("c"), event("d")])
    assert inspect_product(None, product).evidence_reference is None
    history.append(event("e", "Egg", supersedes="c"))
    assert inspect_product(None, product).evidence_reference == "d"


@pytest.mark.parametrize(
    "text,expected",
    [
        ("  COCOA   butter ", "cocoa_butter"),
        ("ＡＬＭＯＮＤＳ", "almond"),
        ("Groundnuts", "peanut"),
        ("Peanuts", "peanut"),
        ("SOYA", "soy"),
        ("Sugar-cane fiber", "sugarcane_fibre"),
        ("Refined Wheat Flour (Maida)", "refined_wheat_flour"),
        ("Iodized salt", "iodised_salt"),
    ],
)
def test_normalization(text, expected):
    result = interpret(text, evidence_reference="fixture")
    (item,) = result.observations
    assert item.canonical_id == expected
    assert result.original_text == text and item.raw == text[item.start : item.end]
    assert result.evidence_reference == "fixture"
    assert Interpretation.model_validate_json(result.model_dump_json()) == result


@pytest.mark.parametrize(
    "text,code",
    [
        ("INS 150d", "150d"),
        ("INS150D", "150d"),
        ("E150d", "150d"),
        ("Colour (150 d)", "150d"),
        ("Color（１５０ Ｄ）", "150d"),
        ("Emulsifier (471)", "471"),
        ("E 471", "471"),
        ("INS-471", "471"),
        ("Thickeners-E 1442", "1442"),
    ],
)
def test_identifier(text, code):
    obs = interpret(text).observations
    assert [(o.additive_id, o.additive_status) for o in obs if o.additive_id] == [(code, "recognized")]


def test_exact_identifier_preserves_repetition_and_subclass():
    obs = interpret("INS 150, Colour (150 d), INS 503, E503(ii), INS 503 ii, INS 471, E471, E1599").observations
    codes = [o for o in obs if o.additive_id]
    assert [o.additive_id for o in codes] == ["150", "150d", "503", "503(ii)", "503(ii)", "471", "471", "1599"]
    assert codes[0].unresolved and codes[3].unresolved and codes[-1].origin == "unknown"
    assert codes[2].additive_status == "recognized" and codes[5].origin == "multiple_possible"
    assert codes[5].start != codes[6].start


@pytest.mark.parametrize(
    "text",
    [
        "322",
        "2024",
        "100 g",
        "Serving size 150 ml",
        "8.1 mg/100 g",
        "Lot 471",
        "Milk (471 g)",
        "Sugar 150%",
        "Nutrition facts: sugar 5%, milk solids 10%",
        "Nutrition information\nSugar 5%\nMilk solids 10%",
        "Sodium 322 mg",
        "50% less sugar",
    ],
)
def test_unrelated_numbers(text):
    rows = interpret(text).observations
    assert rows and all(not r.additive_id for r in rows)
    if text != "Milk (471 g)":
        assert all(r.quantity is None for r in rows)


def test_processing_and_negation_locality():
    items = interpret(
        "Non‑hydrogenated vegetable oil, Hydrogenated vegetable oil, partially hydrogenated oil, "
        "no hydrogenated oil, hydrogenated oil-free, palm oil"
    ).observations
    assert [i.processing for i in items] == [
        "non_hydrogenated",
        "hydrogenated",
        "partially_hydrogenated",
        None,
        None,
        None,
    ]
    assert [i.context for i in items[-3:]] == ["negated", "negated", "direct"]


def test_processing_preserves_children_and_unrelated_warnings():
    oil, palm, warning = interpret(
        "Hydrogenated vegetable fat (10%) (palm oil). Not recommended for infants"
    ).observations
    assert oil.processing == "hydrogenated" and oil.quantity.value == 10
    assert palm.parent == oil.order and palm.canonical_id == "palm_oil"
    assert warning.context == "unresolved"


def test_marketing_claims_never_erase_positive_or_trace_evidence():
    rows = interpret(
        "Eggless mayonnaise. Contains egg, wheat. May contain peanuts and soy. "
        "Manufactured in a facility that also handles nuts. No added sugar, sugar. "
        "Sugar-free. Lactose-free milk. Dairy-free. Vegetarian."
    ).observations
    assert [(r.normalized, r.context) for r in rows] == [
        ("egg", "negated"),
        ("mayonnaise", "direct"),
        ("egg", "contains"),
        ("wheat", "contains"),
        ("peanut", "may_contain"),
        ("soy", "may_contain"),
        ("nuts", "cross_contact"),
        ("added sugar", "negated"),
        ("sugar", "direct"),
        ("sugar", "negated"),
        ("lactose", "negated"),
        ("milk", "direct"),
        ("dairy", "negated"),
        ("vegetarian", "dietary_claim"),
    ]


def test_no_substring_inference_or_origin_default():
    rows = interpret(
        "Sugarcane fibre, cocoa butter, coconut milk, eggplant, natural flavors, mysterious compound"
    ).observations
    assert not {"egg", "sugar", "milk", "butter"}.intersection(o.canonical_id for o in rows)
    assert rows[4].rule == "ambiguous name" and rows[4].origin == "unknown"
    assert rows[-1].canonical_id is None and rows[-1].unresolved
    milk, butter, declared, ambiguous = interpret("Milk, dairy butter, INS 322 from Soy, E 471").observations
    assert milk.canonical_id == "milk" and butter.canonical_id == "butter"
    assert declared.origin == "plant" and declared.origin_basis == "declared from soy"
    assert ambiguous.origin == "multiple_possible"


def test_nested_spans_order_and_quantity_basis():
    text = "Ingredients: Chocolate chips (8%) (sugar 12%, cocoa solids, cocoa butter, emulsifier (INS 322))."
    r = interpret(text)
    assert [o.parent for o in r.observations] == [None, 0, 0, 0, 0, 4]
    assert [o.order for o in r.observations] == list(range(6))
    assert [o.normalized for o in r.observations] == [
        "chocolate chips",
        "sugar",
        "cocoa solids",
        "cocoa butter",
        "emulsifier",
        "322",
    ]
    assert all(o.raw == text[o.start : o.end] for o in r.observations)
    assert r.observations[0].quantity.basis == "product"
    assert r.observations[1].quantity.basis == "unknown"
    assert r.observations[-1].raw == "INS 322" and r.observations[-1].context == "compound"


def test_quantity_literals_are_not_redistributed():
    obs = interpret(
        "Whole wheat flour (45%), Cocoa powder 5%, Fruit content 20%, Milk solids (10%), "
        "Rice (60%), Salt, sugar (0%), water (20 ml)"
    ).observations
    assert [o.quantity.value if o.quantity else None for o in obs] == [45, 5, 20, 10, 60, None, 0, 20]
    assert obs[-1].quantity.unit == "ml" and obs[-1].quantity.basis == "unknown"
    assert all(o.quantity.unit == "%" for o in obs[:5])


@pytest.mark.parametrize(
    "text",
    [
        "chips (salt, sugar",
        "flour [salt)",
        "milk )",
        "flavour ()",
        "mix (" * 18 + "sugar" + ")" * 18,
        "eggless " * 50 + "cake",
    ],
)
def test_malformed_or_deep_input_is_preserved(text):
    r = interpret(text)
    assert r.original_text == text and any(o.unresolved for o in r.observations)
    assert all(o.raw == text[o.start : o.end] for o in r.observations)
    assert interpret(text).model_dump_json() == r.model_dump_json()


@pytest.mark.parametrize("text", [None, "", "   "])
def test_absent(text):
    result = interpret(text)
    assert result.original_text == text and not result.observations and result.evidence_reference is None


def test_catalogue_read_only_and_public_contract(tmp_path):
    backend = Path(__file__).resolve().parents[1]
    path = tmp_path / "shadow.db"
    restore_catalogue(backend / "data/catalogue.json", path)
    before = path.read_bytes()
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        report = impact(db)
        assert report == impact(db)
        assert report["counts"]["products"] == {"real": 922, "demo": 8, "total": 930}
        assert report["counts"]["available_text"]["total"] == 674
        expected = json.loads((backend.parent / "docs/phase-2c1-impact.json").read_text(encoding="utf8"))
        for data in (expected, report):
            data["counts"].pop("exact_evidence_reference")  # private events absent from public v1
        assert report == expected
        for (raw,) in db.execute("SELECT json_extract(data,'$.ingredients_text') FROM products"):
            parsed = interpret(raw)
            assert all(
                o.raw == raw[o.start : o.end] and (o.parent is None or o.parent < o.order) for o in parsed.observations
            )
    assert path.read_bytes() == before
    repo = ProductRepository(str(path))
    service = ProductService(repo)
    with TestClient(create_app(Settings(off_enabled=False, seed_samples=False), service)) as client:
        url = "/v1/products/8906131685029"
        old = client.get(url).json()
        interpret(old["product"]["ingredients_text"])
        assert old == client.get(url).json()
        assert set(old) == {"product", "score", "rank", "evidence", "assessment"}
        assert old["score"]["method_version"] == "0.2.1-draft" and old["score"]["score"] == 49
        assert old["assessment"]["mode"] == "shadow"
    repo._conn.close()
