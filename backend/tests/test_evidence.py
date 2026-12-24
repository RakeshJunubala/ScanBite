"""Pilot decisions are descriptive even when the legacy score disagrees."""

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.models import DataStatus, Product, ProductResult
from app.plausibility import CORE
from app.repository import ProductRepository
from app.scoring import score_product
from app.service import ProductService
from app.sources.off import map_off_product

CODE = "8900000000012"
PANEL = {"energy_kcal": 200, "sugars_g": 3, "saturated_fat_g": 2, "sodium_mg": 30}


def fixture(panel=None, text="Rice", **extra):
    return Product(
        barcode=CODE, name="Fixture", nutriments=PANEL if panel is None else panel, ingredients_text=text, **extra
    )


@pytest.fixture
def service():
    return ProductService(ProductRepository(":memory:"))


@pytest.mark.parametrize("field", CORE)
def test_zero_and_one_gap_are_distinct(service, field):
    zero = service.result(fixture(dict.fromkeys(CORE, 0), is_drink=True))
    assert zero.evidence.core[field] == "zero"
    assert zero.assessment.composite_eligible
    gap = service.result(fixture({**PANEL, field: None}, text=None))
    assert gap.evidence.core[field] == "missing"
    assert gap.evidence.missing_core == [field]
    assert gap.assessment.state == "partial_nutrition"
    assert not gap.assessment.composite_eligible
    assert gap.score.score is not None


@pytest.mark.parametrize("text", [None, "", "  \t\n"])
def test_no_ingredients(service, text):
    result = service.result(fixture(text=text))
    assert result.evidence.ingredient_text == "missing"
    assert result.assessment.state == "provisional_nutrition"
    assert not result.assessment.composite_eligible
    assert result.evidence.nutrition_rating == "calculated"


@pytest.mark.parametrize("n", [2, 3, 4])
def test_multiple_gaps(service, n):
    result = service.result(fixture({**PANEL, **dict.fromkeys(CORE[:n])}))
    assert result.evidence.missing_core == list(CORE[:n])
    assert result.evidence.nutrition_rating == "unrated"
    assert result.assessment.state == "unknown"


@pytest.mark.parametrize(
    "patch,field,state",
    [
        ({"sodium_mg": -1}, "sodium_mg", "invalid"),
        ({"sodium_mg": float("nan")}, "sodium_mg", "invalid"),
        ({"energy_kcal": 901}, "energy_kcal", "invalid"),
        ({"sugars_g": 101, "sodium_mg": None}, "sugars_g", "invalid"),
        ({"fat_g": 0}, "saturated_fat_g", "contradictory"),
        ({"added_sugars_g": 10}, "sugars_g", "contradictory"),
        ({"energy_kcal": 0, "fat_g": 10}, "energy_kcal", "contradictory"),
        (dict.fromkeys(CORE, 0), "energy_kcal", "contradictory"),
    ],
)
def test_rejected_core_survives_storage(service, patch, field, state):
    product = fixture({**PANEL, **patch})
    service.repo.upsert(product)
    result = service.lookup(CODE)
    assert result.evidence.core[field] == state
    assert result.evidence.missing_core == [k for k in CORE if getattr(product.nutriments, k) is None]
    assert result.assessment.state == "unknown"
    assert result.product.nutriments.model_dump()[field] is None
    assert service.search("Fixture")[0].evidence == result.evidence
    assert result.score == score_product(product)
    service.repo.upsert(fixture())
    assert service.lookup(CODE).assessment.composite_eligible


def test_evidence_is_not_verification(service):
    p = fixture(
        text="Colour E120, emulsifier INS 471, E999",
        labels=["vegetarian"],
        additives=["en:e471", "E1599", "E9999"],
        traces=["milk"],
    )
    service.repo.upsert(p, source_version="fixture-v2")
    result = service.lookup(CODE)
    e = result.evidence
    assert result.assessment.state == "eligible" and result.assessment.mode == "shadow"
    assert e.source_version == "fixture-v2" and e.provenance == DataStatus.community
    assert e.vegetarian_claim == "claimed" and e.source_labels == ["vegetarian"]
    assert e.inferred_animal_additives == ["120"]
    assert {"1599", "E9999"} <= set(e.unknown_additive_codes)
    assert set(e.unknown_additive_codes) | {"471"} == set(e.unresolved_additive_origins)
    assert e.reported_allergens is None and e.reported_traces == ["milk"]
    assert e.allergen_evidence == "unknown"
    assert e.exhaustive_ingredients == e.freshness == e.human_verification == "unknown"
    assert e.independent_packaging_evidence == "unknown"


def test_record_status_does_not_invent_label_evidence(service):
    result = service.result(fixture(status="verified", allergens=["wheat"], labels=[" "]))
    e = result.evidence
    assert e.human_verification == "record_marked_verified"
    assert e.independent_packaging_evidence == e.vegetarian_claim == "unknown"
    assert e.source_labels is e.reported_traces is e.source_version is None
    assert e.allergen_evidence == "reported" and e.reported_allergens == ["wheat"]


def test_shadow_does_not_filter_alternatives_or_mix_populations(service):
    service.repo.upsert(fixture({**PANEL, "sugars_g": 40}, category="biscuits"))
    better = fixture(text=None, category="biscuits").model_copy(update={"barcode": "8901058000269"})
    service.repo.upsert(better, source_version="fixture")
    service.repo.upsert(better.model_copy(update={"barcode": "2000000000015", "status": DataStatus.sample}))
    (alternative,) = service.alternatives(CODE)
    assert alternative.product.barcode == better.barcode
    assert alternative.assessment.state == "provisional_nutrition"
    assert alternative.evidence == service.lookup(better.barcode).evidence
    assert alternative.evidence.source_version == "fixture"


@pytest.mark.parametrize("sugar,expected", [("bad", "invalid"), (-1, "invalid"), (None, "missing"), (0, "zero")])
def test_external_first_cached_and_reopened_api(tmp_path, sugar, expected):
    class Source:
        calls = 0

        def fetch(self, code):
            self.calls += 1
            return map_off_product(
                code,
                {
                    "product_name": "Fixture",
                    "ingredients_text": "Rice",
                    "nutriments": {
                        "sugars_100g": sugar,
                        "energy-kcal_100g": 200,
                        "saturated-fat_100g": 2,
                        "sodium_100g": 0.03,
                    },
                },
            )

    db = str(tmp_path / "isolated.db")
    source = Source()
    url = f"/v1/products/{CODE}"
    with TestClient(create_app(service=ProductService(ProductRepository(db), source))) as client:
        first = client.get(url).json()
        assert first == client.get(url).json() == client.get("/v1/search?q=Fixture").json()[0]
        assert source.calls == 1
    with TestClient(create_app(Settings(database_path=db, seed_samples=False, off_enabled=False))) as client:
        assert first == client.get(url).json()
    assert first["evidence"]["core"]["sugars_g"] == expected
    assert (
        first["assessment"]["state"]
        == {"invalid": "unknown", "missing": "partial_nutrition", "zero": "eligible"}[expected]
    )
    assert first["score"]["method_version"] == "0.2.1-draft"
    assert first["assessment"]["policy_version"] == "pilot-1"
    assert first["evidence"]["schema_version"] == "1.0.0"
    assert "_core_flags" not in first["product"]
    legacy = ProductResult.model_validate({k: first[k] for k in ("product", "score", "rank")})
    assert legacy.evidence is legacy.assessment is None


def test_submission_cannot_assert_verification_or_cache_flags(service):
    with TestClient(create_app(Settings(admin_token="fixture"), service)) as client:
        product = fixture({**PANEL, "sodium_mg": -1}, status="verified").model_dump(mode="json")
        product["_core_flags"] = {"sodium_mg": "zero"}
        body = {"product": product, "submitted_by": "private@example.test"}
        response = client.post("/v1/products", json=body, headers={"X-Admin-Token": "fixture"})
        assert response.status_code == 201 and "private@example.test" not in response.text
        assert response.json() == client.get(f"/v1/products/{CODE}").json()
        e = response.json()["evidence"]
        assert e["provenance"] == "provisional" and e["human_verification"] == "unknown"
        assert e["core"]["sodium_mg"] == "invalid" and e["core"]["energy_kcal"] == "withheld"
