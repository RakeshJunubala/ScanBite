from contextlib import closing

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.models import Product, ProductResult, ScoreResult
from app.rating import RatingService
from app.repository import ProductRepository
from app.service import ProductService
from scripts.rating_lab import lab

CODE = "8901030872693"
URL = "/v1/products/" + CODE
SETTINGS = Settings(database_path=":memory:", off_enabled=False, seed_samples=False, admin_token="fixture")


@pytest.fixture
def repo():
    store = ProductRepository(":memory:")
    with closing(store._conn):
        yield store


def product(code=CODE, sugar=None, ingredients="Hydrogenated fat, salt"):
    return Product(
        barcode=code,
        name="Example " + code,
        category="snacks",
        ingredients_text=ingredients,
        nutriments={"energy_kcal": 300, "sugars_g": sugar, "saturated_fat_g": 2, "sodium_mg": 100},
    )


def withheld(row):
    score = row["score"]
    assert score["score"] is None and score["verdict"] == "unknown" and row["rank"] is None
    assert score["rating"]["withheld"] and score["breakdown"]["nutrition"] is None
    assert not any(p["penalty"] for p in score["processing"])
    assert "Low in" not in score["reason"]
    assert ProductResult.model_validate(row).score.score is None


def test_external_cached_and_secondary_routes(repo):
    class Source:
        calls = 0

        def fetch(self, code):
            self.calls += 1
            return product(code)

    source = Source()
    with TestClient(create_app(SETTINGS, RatingService(repo, source))) as c:
        first = c.get(URL)
        assert first.headers["cache-control"] == "no-store"
        withheld(first.json())
        assert first.json()["score"]["processing"][0]["key"] == "hydrogenated_fat"
        assert first.json() == c.get(URL + "?rating=off").json()
        withheld(c.get(URL + "?review=true&policy=declarations-0.1.2").json())
        withheld(c.get("/v1/search?q=Example").json()[0])
        assert c.get(URL + "/alternatives").json() == []
        assert source.calls == 1
        score = c.post("/v1/score", json=product().model_dump(mode="json")).json()
        assert ScoreResult.model_validate(score).score is None
        assert score["rating"]["state"] == "partial_nutrition"
        assert (
            c.post("/v1/score", json=product(sugar=2, ingredients=None).model_dump(mode="json")).json()["score"] is None
        )
        assert c.post("/v1/score", json=product(sugar=2).model_dump(mode="json")).json()["score"] is not None


def test_submission_and_rollback(repo):
    with TestClient(create_app(SETTINGS, RatingService(repo))) as c:
        response = c.post(
            "/v1/products", headers={"X-Admin-Token": "fixture"}, json={"product": product().model_dump(mode="json")}
        )
        assert response.status_code == 201
        withheld(response.json())
    with TestClient(create_app(SETTINGS, ProductService(repo))) as c:
        legacy = c.get(URL).json()["score"]
        assert "rating" not in legacy and legacy["score"] is not None
        assert "partial nutrition" in legacy["reason"] and "Low in" not in legacy["reason"]


def test_filter_before_limit_and_invalidate(repo):
    service = RatingService(repo)
    repo.upsert(product(sugar=44))
    for i in range(8):
        repo.upsert(product(str(i), sugar=3, ingredients=None))
    assert not service.alternatives(CODE)
    assert not service.lookup(CODE).rank
    for i in range(7):
        repo.upsert(product("eligible" + str(i), sugar=20))
    assert service.lookup(CODE).rank.total == 8
    best = service.alternatives(CODE, limit=1)
    assert len(best) == 1 and best[0].product.barcode.startswith("eligible")
    repo.upsert(product("eligible0", sugar=3, ingredients=None))
    assert not service.lookup(CODE).rank


def test_default_is_independent_of_environment(repo, monkeypatch):
    monkeypatch.setenv("EXPO_PUBLIC_RATING_REVIEW", "pilot-1")
    monkeypatch.setenv("RATING_POLICY", "pilot-1")
    repo.upsert(product())
    with TestClient(create_app(SETTINGS, ProductService(repo))) as c:
        assert "rating" not in c.get("/health").json()
        assert c.get(URL + "?policy=pilot-1").json()["score"]["score"] is not None


def test_lab_refuses_unsupported_or_persistent_inputs(tmp_path):
    file = tmp_path / "copy.db"
    file.touch()
    with pytest.raises(ValueError, match="Unsupported"):
        lab(file, "pilot-2")
    with pytest.raises(ValueError, match="disposable"):
        lab(file, "pilot-1")
    repo = ProductRepository(str(file))
    with closing(repo._conn), pytest.raises(ValueError, match="memory"):
        RatingService(repo)
