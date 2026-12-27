"""Reviewed declaration fixtures. Outcomes are policy expectations, never clinical ground truth."""

import inspect
import json
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.dietary_shadow import Assessment, assess
from app.history import Event
from app.main import create_app
from app.models import Product
from app.repository import ProductRepository
from app.service import ProductService
from scripts.catalogue_snapshot import restore_catalogue
from scripts.declaration_audit import audit

ROOT = Path(__file__).resolve().parents[2]


def synthetic(text, **tags):
    return Product(barcode="00000000", name="Synthetic", ingredients_text=text, nutriments={}, **tags)


# Each case checks only the named dimensions. Unknown means evidence is insufficient.
SYNTHETIC = [
    (
        "Eggless mayonnaise",
        {"egg": "unknown", "vegetarian": "unknown"},
        "Eggless is a claim and this emulsion has no ingredient breakdown",
    ),
    (
        "Eggless, egg powder",
        {"egg": "contains", "vegetarian": "incompatible", "eggetarian": "compatible"},
        "Egg powder is positive even with eggless wording",
    ),
    (
        "Contains wheat",
        {"wheat": "contains", "gluten": "contains", "egg": "unknown"},
        "Explicit wheat declaration without a list",
    ),
    ("May contain peanuts", {"peanut": "may_contain", "treenut": "unknown"}, "Precaution only"),
    (
        "Manufactured in a facility handling tree nuts",
        {"treenut": "may_contain", "peanut": "unknown"},
        "Facility wording cannot establish direct presence",
    ),
    (
        "Lactose-free milk",
        {"lactose": "unknown", "milk_protein": "contains", "vegan": "incompatible"},
        "Milk still declared and lactose content unresolved",
    ),
    ("Milk powder", {"milk_protein": "contains", "lactose": "unknown"}, "No lactose determination from milk alone"),
    (
        "Coconut milk, cocoa butter",
        {"milk_protein": "unknown", "vegan": "compatible"},
        "Botanical phrases do not declare dairy",
    ),
    ("Dairy-free, milk solids", {"milk_protein": "contains", "vegan": "incompatible"}, "Claim cannot cancel solids"),
    ("Vegan. Milk solids", {"vegan": "incompatible"}, "Positive ingredient defeats claim"),
    ("Vegetarian. Chicken", {"vegetarian": "incompatible", "eggetarian": "incompatible"}, "Both exclude chicken"),
    ("INS 471", {"vegetarian": "unknown", "vegan": "unknown"}, "Origin not established"),
    ("Natural flavours", {"jain": "unknown", "vegan": "unknown"}, "Source unspecified"),
    (
        "Sugarcane fibre",
        {"vegan": "compatible", "milk_protein": "unknown"},
        "Exact plant phrase without allergen panel",
    ),
    ("No added sugar", {"vegetarian": "unknown"}, "Marketing wording alone"),
    ("Non-hydrogenated vegetable oil", {"vegan": "compatible"}, "Processing qualifier has no diet penalty"),
    (None, {"vegetarian": "unknown", "peanut": "unknown"}, "Missing ingredients and declarations"),
    ("Salt", {"soy": "unknown"}, "No explicit allergen panel"),
    (
        "Chocolate chips (sugar, filling (milk powder, sesame))",
        {"milk_protein": "contains", "sesame": "contains", "vegan": "incompatible"},
        "Nested positive ingredients",
    ),
    ("Chocolate (egg, milk", {"egg": "unknown", "milk_protein": "unknown"}, "Broken group cannot be assessed"),
    ("Barley", {"gluten": "contains", "wheat": "unknown"}, "Gluten cereal distinct from wheat"),
    ("Lactose", {"milk_protein": "unknown", "lactose": "contains"}, "Named sugar alone cannot establish milk protein"),
    ("Onion, garlic", {"jain": "incompatible", "vegetarian": "compatible"}, "Defined root exclusion"),
    (
        "Rice. May contain egg",
        {"egg": "may_contain", "vegetarian": "compatible"},
        "Trace is separate from intended ingredients",
    ),
    ("Rice, ginger", {"jain": "unknown"}, "Practice varies"),
    (
        "Milk, mystery",
        {"milk_protein": "contains", "vegan": "incompatible", "peanut": "unknown"},
        "Uncertainty cannot erase positive presence",
    ),
    (
        "Groundnuts, badam, til, maida",
        {"peanut": "contains", "treenut": "contains", "sesame": "contains", "wheat": "contains"},
        "Indian aliases remain distinct",
    ),
    (
        "May contain chocolate (milk, soy)",
        {"milk_protein": "may_contain", "soy": "may_contain"},
        "Possible exposure inherited by children",
    ),
    ("INS 322 from Soy", {"soy": "contains"}, "Named source, no inference from number"),
    ("Eggplant, nutmeg", {"egg": "unknown", "treenut": "unknown"}, "No substring inference"),
]

ACTUAL = [
    (
        "8904071700024",
        {"peanut": "may_contain", "wheat": "may_contain", "milk_protein": "contains", "sesame": "contains"},
        "Factory lists all four but independent source tags also report milk and sesame",
    ),
    ("8901058851298", {"peanut": "contains"}, "Taste maker names hydrolyzed peanut protein"),
    ("8901058000252", {"peanut": "contains"}, "Nested hydrolysed groundnut protein"),
    (
        "8906131685029",
        {"wheat": "contains", "milk_protein": "contains", "treenut": "may_contain"},
        "Slurrp Farm ingredients plus separate tree nut trace",
    ),
    (
        "8901058000269",
        {"wheat": "contains", "milk_protein": "may_contain", "jain": "incompatible"},
        "MAGGI maida, trace tag and onion powder",
    ),
    ("8901030872693", {"soy": "contains", "egg": "unknown"}, "Soy reported independently of mayonnaise name"),
    (
        "8886467122392",
        {"vegetarian": "unknown", "wheat": "contains"},
        "Pringles has a source tag and unresolved origin",
    ),
    ("8901764042911", {"vegan": "unknown"}, "Thums Up flavour source unresolved"),
    ("8906009070834", {"soy": "contains", "treenut": "contains"}, "Unibic soy and nut declarations"),
    ("8906036300027", {"peanut": "contains", "sesame": "contains"}, "Chikki tag and independent precaution"),
    ("8901063338593", {"wheat": "unknown"}, "Bread name cannot replace missing declarations"),
    (
        "8901262150088",
        {"vegan": "incompatible", "milk_protein": "contains", "lactose": "unknown"},
        "Milk statement without lactose evidence",
    ),
    (
        "8906127550010",
        {"peanut": "contains", "treenut": "none_declared"},
        "Simple roasted peanuts and explicit peanut tag",
    ),
    ("8904335604150", {"vegan": "incompatible"}, "Honey conflicts with vegan tag"),
]


@pytest.fixture(scope="module")
def catalogue(tmp_path_factory):
    path = tmp_path_factory.mktemp("declarations") / "catalogue.db"
    restore_catalogue(ROOT / "backend/data/catalogue.json", path)
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        return {
            key: Product.model_validate_json(data)
            for key, data in db.execute("SELECT barcode,data FROM products ORDER BY barcode")
        }


def check(product, expected, reason):
    result = assess(product)
    for key, status in expected.items():
        assert (result.diets | result.allergens)[key].status == status, reason


@pytest.mark.parametrize("text,expected,reason", SYNTHETIC)
def test_synthetic(text, expected, reason):
    check(synthetic(text), expected, reason)


@pytest.mark.parametrize("barcode,expected,reason", ACTUAL)
def test_catalogue_examples(catalogue, barcode, expected, reason):
    check(catalogue[barcode], expected, reason)


def test_missing_list_and_unrelated_tag():
    r = assess(synthetic(None, allergens=["wheat"], labels=["vegan"]))
    assert r.missing_ingredients and r.allergens["wheat"].declared
    assert r.allergens["egg"].status == "unknown" and r.diets["vegan"].status == "unknown"


def test_distinct_conflicting_evidence(catalogue):
    snack = assess(catalogue["8904071700024"])
    for name in ("milk_protein", "sesame"):
        item = snack.allergens[name]
        assert item.facility and item.declared and not item.direct
    r = assess(synthetic("Eggless. Egg powder. May contain egg. Manufactured on equipment handling eggs."))
    egg = r.allergens["egg"]
    assert egg.direct and egg.traces and egg.facility and egg.negatives and egg.conflicts
    assert egg.status == "contains"
    assert assess(synthetic("Dairy-free, milk")).allergens["milk_protein"].conflicts
    assert assess(synthetic("Vegan. Milk solids")).diets["vegan"].conflicts
    assert assess(synthetic("Vegetarian. Egg")).diets["vegetarian"].conflicts
    assert assess(catalogue["8904335604150"]).diets["vegan"].conflicts
    assert assess(synthetic("Wheat-free, barley")).allergens["gluten"].conflicts == []


def test_scope_and_origin():
    assert assess(synthetic("No milk and egg")).allergens["egg"].negatives
    assert assess(synthetic("No milk and egg. Egg")).allergens["egg"].conflicts
    assert assess(synthetic("Eggless mayonnaise with egg powder")).allergens["egg"].conflicts
    assert assess(synthetic("May contain peanuts and/or tree nuts")).allergens["treenut"].traces
    r = assess(synthetic("Milk. May contain peanuts. Contains egg. INS 471"))
    assert r.allergens["milk_protein"].direct and r.allergens["egg"].declared
    assert not r.allergens["peanut"].direct and r.allergens["peanut"].traces
    assert r.diets["vegan"].origin_uncertainty and r.diets["vegan"].status == "incompatible"
    assert assess(synthetic("Water", additives=["471"])).diets["vegetarian"].status == "unknown"


def test_source_verification_requires_exact_scoped_evidence():
    p = synthetic("Milk", labels=["vegan"])
    base = {"barcode": p.barcode, "scope": "dietary", "evidence_ref": "private", "source_type": "packaging"}
    claim = Event(**base, event_type="observation", payload=["vegan"])
    review = Event(
        **base,
        event_type="review",
        target=claim.event_id,
        verification="verified",
        reviewer_ref="private",
        label_reviewed_at="2025-01-01T00:00:00Z",
    )
    result = assess(p, (claim, review))
    assert result.diets["vegan"].conflicts
    assert result.provenance[-1].source == "packaging" and result.provenance[-1].verification == "verified"
    assert "private" not in result.model_dump_json()
    manufacturer = claim.model_copy(update={"source_type": "manufacturer"})
    assert assess(p, (manufacturer,)).provenance[-1].verification == "unreviewed"
    assert assess(p).provenance[-1].source == "community"
    other = claim.model_copy(update={"payload": ["vegetarian"]})
    assert assess(p, (other,)).provenance[-1].disputed


def test_no_personal_input_or_api_change(catalogue):
    assert list(inspect.signature(assess).parameters) == ["product", "history"]
    repo = ProductRepository(":memory:")
    p = catalogue["8906131685029"]
    repo.upsert(p)
    try:
        with TestClient(create_app(Settings(off_enabled=False, seed_samples=False), ProductService(repo))) as client:
            url = "/v1/products/" + p.barcode
            before = client.get(url).json()
            r = assess(p)
            assert r.mode == "shadow" and r.schema_version == "1.0.0" and r.policy_version == "declarations-0.1.0"
            assert Assessment.model_validate_json(r.model_dump_json()) == r
            assert before == client.get(url).json()
            assert set(before) == {"product", "score", "rank", "assessment", "evidence"}
            assert before["score"]["score"] == 49 and before["assessment"]["mode"] == "shadow"
    finally:
        repo._conn.close()


def test_census(catalogue):
    counts, gaps, register = audit(catalogue.values())
    docs = ROOT / "docs"
    report = json.loads((docs / "phase-2c2-impact.json").read_text(encoding="utf8"))
    assert counts == report["coverage"]
    assert counts["observations"] == 10318 and counts["before_unresolved"] == 5455
    assert counts["before_unresolved_codes"] == counts["after_unresolved_codes"] == 360
    assert len(register) == 231 and len(catalogue) == 930
    for name, rows in (("gaps", gaps), ("discrepancies", register)):
        assert rows == [
            json.loads(line)
            for line in (docs / f"phase-2c2-{name}.jsonl").read_text(encoding="utf8").split("\n")
            if line
        ]
    for row in register:
        assert all(row["ingredients"][s["start"] : s["end"]] == s["raw"] for s in row["spans"])
    for row in gaps:
        assert catalogue[row["barcode"]].ingredients_text[slice(*row["span"])] == row["example"]
    for group in ("real", "demo"):
        rows = [p for p in catalogue.values() if (p.status == "sample") == (group == "demo")]
        assert len(rows) == (922 if group == "real" else 8)
        assessed = [assess(p) for p in rows]
        for p, r in zip(rows, assessed, strict=True):
            assert assess(p) == r
            assert all(o.raw == p.ingredients_text[o.start : o.end] for o in r.ingredients.observations)
            if r.missing_ingredients:
                assert all(a.status != "none_declared" for a in r.allergens.values())
        for key, expected in report["assessments"][group].items():
            items = [(r.diets | r.allergens)[key] for r in assessed]
            for status in {i.status for i in items}:
                assert sum(i.status == status for i in items) == expected[status]
            assert sum(bool(i.conflicts) for i in items) == expected["conflicts"]
