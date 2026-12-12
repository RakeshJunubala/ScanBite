"""All public scoring paths must agree with the existing storage sanitiser."""
import json

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import Settings
from app.main import create_app
from app.models import Nutriments, Product
from app.plausibility import CORE, sanitise_product
from app.repository import ProductRepository
from app.scoring import score_product
from app.service import ProductService
from app.sources.off import OpenFoodFactsClient

VALID = {"energy_kcal": 350, "sugars_g": 3, "saturated_fat_g": 2, "sodium_mg": 300}
CODE = "8900000000012"


@pytest.mark.parametrize("nutrition", [VALID, {}, {"energy_kcal": 350, "sugars_g": 3, "saturated_fat_g": 2},
                                       {**VALID, "sodium_mg": -1}, {**VALID, "sodium_mg": 118_000},
                                       {**VALID, "sugars_g": float("nan")},
                                       {**VALID, "protein_g": float("inf")}])
def test_first_lookup_cached_lookup_storage_and_direct_score_agree(nutrition):
    p = Product(barcode=CODE, name="Fixture", nutriments=nutrition)

    class Source:
        calls = 0

        def fetch(self, code):
            self.calls += 1
            return p

    source = Source()
    repo = ProductRepository(":memory:")
    service = ProductService(repo, source)
    first = service.lookup(CODE)
    assert first == service.lookup(CODE)
    assert source.calls == 1
    assert first.product == repo.get(CODE) == sanitise_product(p)
    assert first.score == score_product(p)
    # Sanitising twice must not resurrect or further change any measurement.
    assert sanitise_product(first.product) == first.product


@pytest.mark.parametrize("value", [-1, float("nan"), float("inf"), float("-inf")])
def test_invalid_core_values_produce_unknown_not_great(value):
    p = Product(barcode=CODE, name="Fixture", nutriments={**VALID, "sodium_mg": value})
    result = score_product(p)
    assert result.score is None and result.verdict.value == "unknown"
    assert set(result.missing) == set(CORE)


def test_valid_panel_and_original_input_are_unchanged():
    p = Product(barcode=CODE, name="Fixture", nutriments=VALID)
    assert sanitise_product(p) == p
    assert score_product(p).score is not None
    invalid = p.model_copy(update={"nutriments": Nutriments(**{**VALID, "sodium_mg": -1})})
    score_product(invalid)
    assert invalid.nutriments.sodium_mg == -1  # validation is not an in-place repair


@pytest.mark.parametrize("value", ["not a number", {}, []])
def test_malformed_numeric_values_are_rejected_by_the_model(value):
    with pytest.raises(ValidationError):
        Nutriments(**{**VALID, "sodium_mg": value})


@pytest.mark.parametrize("nutrition,expected_status", [({}, 200), (VALID, 200),
    ({**VALID, "sodium_mg": -1}, 200), ({**VALID, "sodium_mg": "NaN"}, 200),
    ({**VALID, "sodium_mg": "invalid"}, 422)])
def test_api_score_and_submission_share_policy_and_saved_values(nutrition, expected_status):
    repo = ProductRepository(":memory:")
    p = {"barcode": CODE, "name": "Fixture", "nutriments": nutrition}
    with TestClient(create_app(Settings(seed_samples=False, admin_token="fixture"), ProductService(repo))) as client:
        score = client.post("/v1/score", json=p)
        submitted = client.post("/v1/products", json={"product": p}, headers={"X-Admin-Token": "fixture"})
        assert score.status_code == expected_status
        assert submitted.status_code == (201 if expected_status == 200 else expected_status)
        if expected_status == 422:
            assert repo.count() == 0 and repo.submissions(CODE) == []
            return
        stored = repo.get(CODE)
        response = submitted.json()
        assert response["product"]["nutriments"] == stored.nutriments.model_dump()
        assert response["score"] == score.json() == client.get(f"/v1/products/{CODE}").json()["score"]
        assert json.loads(stored.model_dump_json())["nutriments"] == response["product"]["nutriments"]


def test_external_malformed_measurement_is_missing_and_cached_consistently():
    import httpx

    source = OpenFoodFactsClient("https://fixture.test", "Test/1", client=httpx.Client(
        transport=httpx.MockTransport(lambda request: httpx.Response(200, json={
            "status": 1, "product": {"product_name": "Fixture", "nutriments": {
                "energy-kcal_100g": 350, "sugars_100g": "bad", "saturated-fat_100g": 2, "sodium_100g": .3,
            }},
        }))))
    service = ProductService(ProductRepository(":memory:"), source)
    first = service.lookup(CODE)
    assert first == service.lookup(CODE)
    assert first.product.nutriments.sugars_g is None
    assert first.score.incomplete and first.score.missing == ["sugars_g"]
