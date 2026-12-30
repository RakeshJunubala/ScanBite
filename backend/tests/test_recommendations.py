from contextlib import closing

import pytest
from fastapi.testclient import TestClient

from app.comparability import classify, family
from app.config import Settings
from app.main import create_app
from app.models import Product
from app.rating import RatingService
from app.recommendations import Engine, differences, eligible
from app.repository import ProductRepository
from scripts.recommendation_lab import attach

CODE = "8901030872693"
URL = f"/v1/products/{CODE}/recommendations"


def cookie(code=CODE, sugar=40, name="Chocolate cookie", **kw):
    return Product(
        barcode=code,
        name=name,
        brand="Test",
        category="biscuits",
        ingredients_text="Wheat flour, cocoa, salt",
        nutriments=dict(energy_kcal=400, sugars_g=sugar, sodium_mg=120, saturated_fat_g=5, **kw),
    )


@pytest.fixture
def engine():
    repo = ProductRepository(":memory:")
    with closing(repo._conn):
        repo.upsert(cookie())
        yield Engine(RatingService(repo))


def test_bounded_purpose_and_basis():
    p = cookie()
    p.category = "pasta"
    p.name = "Wheat penne"
    assert classify(p).basis == "100 g dry"
    for name in ("Prepared pasta", "Fresh pasta", "Pasta sauce", "Unclear"):
        p.name = name
        assert classify(p) is None
    p.name = "Wheat penne"
    p.nutriments.energy_kcal = 130
    assert classify(p) is None
    p.nutriments.energy_kcal = 400
    p.category = "breakfast-cereals"
    p.name = "Pancake mix"
    pancakes = classify(p)
    p.name = "Oats"
    assert classify(p).purpose != pancakes.purpose
    p.name = "Cola"
    p.category = "soft-drinks"
    p.ingredients_text = "Carbonated water"
    assert classify(p) is None
    p.is_drink = True
    assert classify(p).basis == "100 ml"


def test_zero_missing_and_tradeoff():
    a = cookie(sugar=0, protein_g=4)
    b = cookie(sugar=1, protein_g=6, fibre_g=1)
    facts = {d["key"]: d for d in differences(a.nutriments, b.nutriments)}
    assert facts["sugars_g"]["percent"] is None
    assert facts["sugars_g"]["effect"] == "tradeoff"
    assert facts["protein_g"]["percent"] == 50
    assert "fibre_g" not in facts


def test_cache_families_and_order(engine):
    svc = engine.service
    source = svc.lookup(CODE)
    assert engine.evaluate(source)[0]["state"] == "no_match"
    first = cookie("b", 10, "Chocolate cookie 100 g")
    second = cookie("a", 10, "Chocolate cookie 200 g")
    assert family(first) == family(second)
    for p in (first, second, cookie("z", 0, "Marie"), cookie("missing", None)):
        svc.repo.upsert(p)
    r, why, _ = engine.evaluate(source)
    assert [i["candidate"]["product"]["barcode"] for i in r["items"]] == ["a", "z"]
    assert why["duplicate"] == why["evidence"] == 1
    assert r["items"][0]["other_packs"] == 1
    assert r == engine.evaluate(source)[0]
    first.ingredients_text += " , almond"
    assert family(first) != family(second)
    svc.repo.upsert(first)
    assert len(engine.evaluate(source)[0]["items"]) == 3
    assert engine.evaluate(svc.lookup("z"))[0]["state"] == "no_gain"
    with svc.repo._tx() as cur:
        cur.execute("UPDATE products SET score=NULL WHERE barcode='z'")
    assert len(engine.evaluate(source)[0]["items"]) == 2
    assert engine.evaluate(svc.lookup("z"))[0]["state"] == "insufficient_evidence"
    with pytest.raises(ValueError):
        engine.evaluate(source, 2)


def test_insufficient_and_discovery(engine):
    svc = engine.service
    svc.repo.upsert(cookie("x", None))
    source = svc.lookup(CODE)
    assert engine.evaluate(source)[0]["state"] == "insufficient_evidence"
    r = engine.evaluate(svc.lookup("x"))[0]
    assert r["state"] == "source_unrated" and r["source_score"] is None
    assert r["items"][0]["points"] is None and not r["items"][0]["changes"]
    source.product.nutriments.sodium_mg = 0
    assert not eligible(source)
    source.product.nutriments.sodium_mg = 100
    source.score.method_version = "other"
    assert not eligible(source)


def test_route_is_explicit_and_cached(engine):
    settings = Settings(database_path=":memory:", seed_samples=False, off_enabled=False, admin_token="fixture")
    with TestClient(create_app(settings)) as c:
        assert c.get(URL).status_code == 404

    class Fixture:
        calls = 0

        def fetch(self, code):
            self.calls += 1
            return cookie(code)

    repo = ProductRepository(":memory:")
    source = Fixture()
    repo.upsert(cookie("other", 0))
    sample = cookie("demo", 0)
    from app.models import DataStatus

    sample.status = DataStatus.sample
    repo.upsert(sample)
    with closing(repo._conn), TestClient(attach(create_app(settings, RatingService(repo, source)))) as c:
        assert c.get(URL + "?version=2").status_code == 406
        r = c.get(URL).json()
        assert r == c.get(URL).json() and source.calls == 1
        assert len(r["items"]) == 1 and r["items"][0]["candidate"]["product"]["barcode"] == "other"
        assert "history" not in r["items"][0]["candidate"]["evidence"]
