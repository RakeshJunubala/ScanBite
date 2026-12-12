"""Stored fictional products must never leak into the real catalogue or its peers."""
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import build_service, create_app
from app.models import DataStatus, Product, ProductResult
from app.repository import ProductRepository
from app.scoring import score_product
from app.seed import load_samples, seed
from app.service import MIN_CATEGORY_FOR_RANK, ProductService
from scripts import export_demo


def product(code: str, status: DataStatus, sugar: float = 20) -> Product:
    return Product(
        barcode=code, name=f"Needle {status.value}", brand="Shared Brand", category="biscuits",
        status=status,
        nutriments={"energy_kcal": 450, "sugars_g": sugar, "saturated_fat_g": 8, "sodium_mg": 300},
    )


@pytest.fixture
def mixed():
    repo = ProductRepository(":memory:")
    for code, status in zip(
        ("8900000000012", "8901058000269", "8901058022193"),
        (DataStatus.community, DataStatus.provisional, DataStatus.verified), strict=True,
    ):
        repo.upsert(product(code, status))
    # Its higher score makes filtering AFTER LIMIT an observable failure.
    repo.upsert(product("2000000000015", DataStatus.sample, sugar=0))
    return repo


@pytest.mark.parametrize("query", ["needle", "shared brand"])
def test_search_filters_both_name_and_brand_matches_before_limit(mixed, query):
    assert len(mixed.search(query)) == 3
    assert all(p.status is not DataStatus.sample for p in mixed.search(query, limit=1))
    assert len(mixed.search(query, limit=1)) == 1
    assert [p.barcode for p in mixed.search(query, sample_only=True)] == ["2000000000015"]


def test_real_search_keeps_unscored_products(mixed):
    mixed.upsert(Product(barcode="8901058000290", name="Needle unscored", status=DataStatus.community))
    assert len(mixed.search("needle")) == 4
    assert "8901058000290" in {p.barcode for p in mixed.search("needle")}


def test_alternative_candidates_never_mix_real_and_demo_products(mixed):
    real = mixed.alternatives("biscuits", 0, exclude="none", limit=1)
    assert len(real) == 1 and real[0].status is not DataStatus.sample
    assert len(mixed.alternatives("biscuits", 0, exclude="none")) == 3
    assert len(mixed.alternatives("biscuits", 0, exclude=real[0].barcode)) == 2
    demo = mixed.alternatives("biscuits", 0, exclude="none", sample_only=True)
    assert [p.barcode for p in demo] == ["2000000000015"]


def test_samples_change_neither_real_rank_numerator_nor_denominator():
    repo = ProductRepository(":memory:")
    for i in range(MIN_CATEGORY_FOR_RANK):
        repo.upsert(product(f"890000000{i:04d}", DataStatus.community, sugar=i * 4))
    svc = ProductService(repo)
    before = svc.lookup("8900000000003")
    assert before.rank is not None
    for i in range(10):
        repo.upsert(product(f"200000000{i:04d}", DataStatus.sample, sugar=0 if i % 2 else 40))
    after = svc.lookup("8900000000003")
    assert after.rank == before.rank
    assert after.score == before.score
    assert svc.lookup("2000000000000").rank.total == 10


def test_real_and_demo_rank_thresholds_are_separate():
    repo = ProductRepository(":memory:")
    for i in range(MIN_CATEGORY_FOR_RANK - 1):
        repo.upsert(product(f"890000000{i:04d}", DataStatus.community))
    repo.upsert(product("2000000000015", DataStatus.sample))
    svc = ProductService(repo)
    assert svc.lookup("8900000000000").rank is None
    assert svc.lookup("2000000000015").rank is None
    repo.upsert(product("8901058000269", DataStatus.community))
    assert svc.lookup("8900000000000").rank.total == MIN_CATEGORY_FOR_RANK
    assert svc.lookup("2000000000015").rank is None


def test_api_search_and_alternatives_exclude_existing_samples(mixed):
    # Worse real product must have real alternatives despite the higher-scoring demo.
    mixed.upsert(product("8901058000290", DataStatus.community, sugar=40))
    service = ProductService(mixed)
    with TestClient(create_app(Settings(seed_samples=False), service)) as client:
        response = client.get("/v1/search", params={"q": "needle", "limit": 1})
        assert response.status_code == 200
        assert len(response.json()) == 1
        assert response.json()[0]["product"]["status"] != "sample"
        response = client.get("/v1/products/8901058000290/alternatives", params={"limit": 1})
        assert response.status_code == 200
        assert len(response.json()) == 1
        assert response.json()[0]["product"]["status"] != "sample"
        # Explicit demo lookup remains available, with no cross-catalogue recommendations.
        response = client.get("/v1/products/2000000000015")
        assert response.json()["product"]["status"] == "sample"
        assert response.json()["rank"] is None
        assert client.get("/v1/products/2000000000015/alternatives").json() == []


def test_default_startup_does_not_seed_but_local_demo_opt_in_does(monkeypatch):
    monkeypatch.delenv("SEED_SAMPLES", raising=False)
    settings = Settings(database_path=":memory:", off_enabled=False)
    assert settings.seed_samples is False
    assert build_service(settings).repo.count() == 0
    monkeypatch.setenv("SEED_SAMPLES", "true")
    settings = Settings(database_path=":memory:", off_enabled=False)
    svc = build_service(settings)
    assert settings.seed_samples is True and svc.repo.count() == 8
    assert svc.search("sample") == []
    assert len(svc.alternatives("2000000000015")) == 2


def test_demo_export_preserves_bundled_products_and_recommendations(tmp_path, monkeypatch):
    destination = tmp_path / "demo.json"
    monkeypatch.setattr(export_demo, "OUT", destination)
    export_demo.main()
    exported = json.loads(destination.read_text(encoding="utf-8"))
    bundled = json.loads((Path(__file__).parents[2] / "mobile/src/demo/demoData.json").read_text(encoding="utf-8"))
    # Keep demo identities/links; the existing bundle predates the current scorer.
    assert {code: Product.model_validate(r["product"]) for code, r in exported["products"].items()} == {
        code: Product.model_validate(r["product"]) for code, r in bundled["products"].items()
    }
    for raw in exported["products"].values():
        result = ProductResult.model_validate(raw)
        assert result.score == score_product(result.product)
    assert exported["alternatives"] == bundled["alternatives"]
    assert len(exported["products"]) == 8
    assert set(exported["products"]) == {p.barcode for p in load_samples()}


def test_backend_demo_alternatives_ignore_real_candidates():
    repo = ProductRepository(":memory:")
    seed(repo)
    baseline = ProductService(repo).alternatives("2000000000015")
    repo.upsert(product("8900000000012", DataStatus.community, sugar=0))
    after = ProductService(repo).alternatives("2000000000015")
    assert after == baseline
    assert len(after) == 2 and all(r.product.status is DataStatus.sample for r in after)
