import pytest

from app.scoring.ingredients import analyse, has_hydrogenated_fat, head, split_ingredients


def test_split_respects_brackets():
    text = "Ingredients: Refined wheat flour (maida) (62%), raising agents [503(ii), 500(ii)], salt."
    assert split_ingredients(text) == [
        "refined wheat flour (maida) (62%)",
        "raising agents [503(ii), 500(ii)]",
        "salt",
    ]


def test_head_strips_nested_brackets():
    assert head("peri peri seasoning (salt, sugar (2%), acid [330])") == "peri peri seasoning"


def test_refined_flour_first_detected():
    s = analyse("Refined wheat flour (maida), sugar, palm oil", [])
    assert s.refined_flour_first
    assert s.added_sugar_top3
    assert s.palm_oil


def test_whole_wheat_first_is_not_refined():
    s = analyse("Whole wheat flour (atta) (80%), jaggery, salt", [])
    assert not s.refined_flour_first
    assert s.added_sugar_top3  # jaggery is added sugar


def test_sugar_inside_a_seasoning_mix_is_not_a_main_ingredient():
    s = analyse("Makhana (85%), rice bran oil, seasoning (salt, sugar, chilli)", [])
    assert not s.added_sugar_top3
    assert s.added_sugar_any


def test_palm_written_in_brackets_is_detected():
    s = analyse("Wheat flour, edible vegetable oil (palm), salt", [])
    assert s.palm_oil


def test_no_added_sugar_claim_is_not_sugar():
    s = analyse("Oats, no added sugar, almonds", [])
    assert not s.added_sugar_any


def test_sweeteners_from_codes_or_words():
    assert analyse("Water, sweetener [955]", ["955"]).sweeteners
    assert analyse("Water, aspartame", []).sweeteners
    assert not analyse("Water, salt", []).sweeteners


def test_hydrogenated_fat():
    assert analyse("Wheat flour, hydrogenated vegetable oil, sugar", []).hydrogenated_fat
    assert analyse("Wheat flour, vanaspati, sugar", []).hydrogenated_fat


@pytest.mark.parametrize("text", [
    "non-hydrogenated oil", "NON HYDROGENATED VEGETABLE OIL", "non‑hydrogenated oil",
    "unhydrogenated fat", "without hydrogenated oil", "no partially hydrogenated fats",
    "free from hydrogenated oil", "hydrogenated-oil-free", "non-vanaspati fat",
    "dehydrogenated material", "hydrogenatedness", "vanaspatine", "oil, no, hydrogenation",
])
def test_hydrogenated_term_negation_and_boundaries(text):
    assert not has_hydrogenated_fat(text)
    assert not analyse(text, [], corrected_hydrogenation=True).hydrogenated_fat


@pytest.mark.parametrize("text", [
    "hydrogenated vegetable oil", "partially hydrogenated fat", "fully hydrogenated fat",
    "vanaspati", "non-hydrogenated oil, hydrogenated palm oil", "no sugar, hydrogenated fat",
    "without hydrogenated oil; vanaspati", "non-vanaspati fat, partially hydrogenated oil",
    "edible oil (hydrogenated)",
])
def test_positive_term_is_not_hidden_by_another_ingredient_negation(text):
    assert analyse(text, [], corrected_hydrogenation=True).hydrogenated_fat


def test_correction_activation_remains_approval_gated():
    text = "Non-hydrogenated oil, sugar"
    assert analyse(text, []).hydrogenated_fat
    assert not analyse(text, [], corrected_hydrogenation=True).hydrogenated_fat
