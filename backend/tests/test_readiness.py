import pytest

from app.declaration_recovery import PREVIEW, recover
from app.declaration_review import review_assessment
from app.models import Product
from app.scoring.engine import score_product


@pytest.mark.parametrize("key", ["sugars_g", "sodium_mg", "saturated_fat_g", "energy_kcal"])
def test_partial(key):
    n = {"sugars_g": 0, "sodium_mg": 0, "saturated_fat_g": 0, "energy_kcal": 200}
    p = Product(name="Test", barcode="12345670", nutriments=n)
    assert "Low in" in score_product(p).reason
    n[key] = None
    p = Product(name="Test", barcode="12345670", nutriments=n)
    score = score_product(p)
    assert score.score is not None and score.missing == [key]
    assert "Low in" not in score.reason and "partial nutrition" in score.reason
    if key != "sugars_g":
        p.nutriments.sugars_g = 40
        assert "High in sugar" in score_product(p).reason


@pytest.mark.parametrize(
    "text,key,status",
    [
        ("Refined Wheat Flour Maida), salt", "gluten", "contains"),
        ("Refined Wheat Flour Ned Palm Oil Invert", "wheat", "contains"),
        ("Refined Wheat Flour Edible Vegetable Oil (Palmolein)", "wheat", "contains"),
        ("Peanut Butter Ingredients: Roasted Peanuts (91%), sugar", "peanut", "contains"),
        ("Honey 20% Almonds 12%, dates", "treenut", "contains"),
        ("Allergen declaration: contains oats, soy&milk.", "soy", "contains"),
        ("Allergen info: Contains peanuts and soya peanut butter (blend)", "soy", "contains"),
        ("Emulsifier (Soy Lecithin E322(i)), sugar", "soy", "contains"),
        ("Salt, hydrolyzed vegetable protein soya), fat", "soy", "contains"),
        ("Salt, soya powder, oil", "soy", "contains"),
        ("Salt, soy crisps, oil", "soy", "contains"),
        ("Dates, protein blend 21% ( soy + WPC), salt", "soy", "contains"),
        ("Salt, emulsifier [lecithin (from soyabean)], oil", "soy", "contains"),
        ("Packed in a factory that handles peanuts, wheat", "peanut", "may_contain"),
        ("In a plant that also processes wheat, milk", "gluten", "may_contain"),
        ("May contain tree nuts, soy *Refers to cocoa", "soy", "may_contain"),
        ("May contain traces of wheat, milk, soy mustard, nuts", "soy", "may_contain"),
        ("May contain: wheat, nut:, sesame seeds soy, milk", "soy", "may_contain"),
        ("May contain: wheat, nut:, sesame seeds soy, milk", "sesame", "may_contain"),
        ("May contain tree nuts, gluten, sesame seed, milk, soya & mustard seed", "soy", "may_contain"),
    ],
)
def test_source_recovery(text, key, status):
    p = Product(name="Test", barcode="12345670", ingredients_text=text)
    review = review_assessment(p, policy=PREVIEW)
    assert review.policy_version == PREVIEW
    assert review.allergens[key].status == status
    extra = list(recover(text, 0))
    assert extra and all(text[o.start : o.end] == o.raw for o in extra)
    assert review_assessment(p).policy_version == "declarations-0.1.1"


@pytest.mark.parametrize(
    "text",
    [
        "No milk, soy crisps, oil",
        "May contain sugar, soya powder, salt",
        "Not packed in a factory that handles peanuts, milk",
        "Emulsifier (E322)",
        "Soy lethi",
        "Cashew buts",
        "No allergen declaration: contains oats, soy&milk.",
        "Tilak Marg",
        "No honey 20% almonds 12%, salt",
    ],
)
def test_no_recovery(text):
    assert not list(recover(text, 0))
