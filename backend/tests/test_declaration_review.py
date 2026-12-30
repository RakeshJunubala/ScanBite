"""Single-product opt-in wire contract and compatibility boundaries."""

from contextlib import closing
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.declaration_review import review_assessment, with_review
from app.dietary_shadow import assess
from app.history import Event, migrate
from app.main import create_app
from app.models import Product
from app.repository import ProductRepository
from app.service import ProductService
from scripts.catalogue_snapshot import restore_catalogue

CODE = "8906131685029"


@pytest.fixture
def repo():
    repo = ProductRepository(":memory:")
    with closing(repo._conn):
        yield repo


@pytest.mark.parametrize("migrated", [True, False])
def test_review_optional_external_then_cached(repo, migrated):
    if migrated:
        repo._conn.execute("BEGIN")
        migrate(repo._conn)
        repo._conn.commit()

    class Source:
        calls = 0

        def fetch(self, barcode):
            self.calls += 1
            return Product(
                barcode=barcode, name="Example", ingredients_text="Milk. May contain peanuts.", nutriments={}
            )

    source = Source()
    with TestClient(create_app(Settings(off_enabled=False), ProductService(repo, source))) as client:
        url = "/v1/products/" + CODE
        first = client.get(url + "?review=true").json()
        assert first == client.get(url + "?review=true").json()
        assert source.calls == 1
        data = first.pop("declaration_review")
        assert data["schema_version"] == "1.0.0" and data["mode"] == "shadow"
        assert data["policy_version"] == "declarations-0.1.1"
        assert data["ingredients"]["vocabulary_version"] == "0.2.0"
        assert data["allergens"]["peanut"]["status"] == "may_contain"
        assert data["allergens"]["milk_protein"]["direct"]
        assert first == client.get(url).json() == client.get(url + "?review=false").json()
        assert first["assessment"]["policy_version"] == "pilot-1"
        assert first["evidence"]["schema_version"] == ("1.1.0" if migrated else "1.0.0")
        if migrated:
            repo.record_event(
                Event(
                    barcode=CODE,
                    event_type="observation",
                    scope="ingredients",
                    source_type="manufacturer",
                    evidence_ref="private-path",
                    payload=data["ingredients"]["original_text"],
                )
            )
            event = repo.history(CODE)[0]
            repo.record_event(
                Event(
                    barcode=CODE,
                    event_type="review",
                    scope="ingredients",
                    target=event.event_id,
                    reviewer_ref="private-reviewer",
                    source_type="packaging",
                    verification="verified",
                    label_reviewed_at="2025-01-01T00:00:00Z",
                    evidence_ref="private-path",
                )
            )
            response = client.get(url + "?review=true")
            assert response.json()["declaration_review"]["provenance"][0]["review_source"] == "packaging"
            for token in (
                "private-path",
                "private-reviewer",
                str(event.event_id),
                "evidence_reference",
                "reviewer_ref",
                '"reference"',
            ):
                assert token not in response.text


def test_large_optional_data_omitted(repo):
    repo.upsert(Product(barcode=CODE, name="Example", ingredients_text="Rice, " * 1500, nutriments={}))
    result = ProductService(repo).lookup(CODE)
    assert with_review(result, []) is result


def test_all_records_unchanged(tmp_path):
    path = tmp_path / "review.db"
    restore_catalogue(Path(__file__).resolve().parents[1] / "data/catalogue.json", path)
    repo = ProductRepository(str(path))
    service = ProductService(repo)
    with closing(repo._conn):
        before = service.alternatives(CODE)
        for (code,) in repo._conn.execute("select barcode from products").fetchall():
            baseline = service.lookup(code)
            enriched = with_review(baseline, [])
            assert enriched.declaration_review.barcode == code
            assert enriched.model_dump(exclude={"declaration_review"}) == baseline.model_dump()
        assert service.alternatives(CODE) == before


@pytest.mark.parametrize(
    "code,start,end,phrase",
    [
        ("8901063014145", 131, 145, "EDIBLE LACTOSE"),
        ("8901491003124", 333, 340, "Lactose"),
    ],
)
def test_recover_only_explicit_wording(tmp_path, code, start, end, phrase):
    path = tmp_path / "review.db"
    restore_catalogue(Path(__file__).resolve().parents[1] / "data/catalogue.json", path)
    repo = ProductRepository(str(path))
    with closing(repo._conn):
        product = repo.get(code)
    before = assess(product)
    after = review_assessment(product)
    assert before.allergens["lactose"].status == "unknown"
    assert after.allergens["lactose"].status == "contains"
    assert after.allergens["lactose"].limitations
    assert after.ingredients.original_text == before.ingredients.original_text == product.ingredients_text
    assert any(o.unresolved and o.start <= start < end <= o.end for o in after.ingredients.observations)
    signal = after.signals[after.allergens["lactose"].direct[0]]
    o = after.ingredients.observations[signal.observation]
    assert (o.start, o.end, o.raw) == (start, end, phrase)
    assert all(
        row.order == i and (row.parent is None or row.parent < i)
        for i, row in enumerate(after.ingredients.observations)
    )


@pytest.mark.parametrize(
    "text",
    [
        "Milk, butter, cocoa solids, lactose-free milk)",
        "Milk, whey, milk powder",
        "May contain sugar, cocoa solids, lactose).",
        "Manufactured in a facility handling sugar, cocoa solids, lactose).",
        "Water, salt, milk products (milk & edible lactose] free, sugar",
        "Rice, sugar, lactose)",
        "Milk, sugar, cocoa solids, lactose) free",
    ],
)
def test_no_lactose_recovery_in_uncertain_contexts(text):
    p = Product(barcode=CODE, name="Synthetic", ingredients_text=text, nutriments={})
    assert review_assessment(p).allergens["lactose"].status != "contains"
