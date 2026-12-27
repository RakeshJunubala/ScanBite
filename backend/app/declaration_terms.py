"""Exact overlay for 2C.1 observations. Keys describe label wording, never clinical status."""

from .ingredient_interpretation import Interpretation, interpret
from .ingredient_vocabulary import NAMES, name_key

VERSION = "0.2.0"

# Local names from catalogue declarations and mobile/src/profile/alerts.ts.
# Only whole phrases. No OCR repair, suffix stripping or additive table changes.
GROUPS = {
    "peanut": "peanut|roasted peanuts|peanut butter|groundnut oil|peanut oil|refined groundnut oil|peanut protein|peanut protein powder|hydrolysed groundnut protein|hydrolyzed groundnut protein|hydrolyzed peanut protein|hydrolysed peanut protein",
    "treenut": "tree nut|tree nuts|almond|cashew|walnut|walnuts|pistachio|pistachios|hazelnut|hazelnuts|pecan|pecans|macadamia|akhrot|pista|almond milk",
    "wheat": "wheat|wheat flour|refined wheat flour|whole wheat flour|whole wheat|wheat gluten|wheat bran|wheat protein",
    "gluten": "gluten|barley|rye",
    "milk_protein": "milk|milk solids|milk powder|whole milk powder|skimmed milk powder|milk protein|milk proteins|casein|whey|whey protein|whey powder|paneer|condensed milk|skimmed milk|cow milk|cheese|yogurt|yoghurt|curd",
    "lactose": "lactose",
    "soy": "soy|soya flour|soy milk|soy lecithin|refined soybean oil|soybean oil|soy protein|soy protein isolate|defatted soy|soy nuggets|soyabean|texturized soy protein flakes|texturized soya protein flakes|soy protein crisps",
    "egg": "egg|egg powder|whole egg powder|egg white|egg yolk|egg whites|dried egg|powdered egg",
    "sesame": "sesame|sesame seed|til|gingelly|sesame oil",
}
ANIMAL = {
    "chicken",
    "chicken meat",
    "dehydrated chicken powder",
    "liquid chicken fat",
    "chicken fat",
    "mutton",
    "beef",
    "pork",
    "fish",
    "prawn",
    "shrimp",
    "crab",
    "meat",
    "anchovy",
    "lard",
    "tallow",
    "animal fat",
    "animal rennet",
    "shellfish",
    "red salmon",
    "salmon",
}
ROOTS = {
    "onion",
    "garlic",
    "potato",
    "dried potato",
    "sweet potato",
    "carrot",
    "beetroot",
    "beet root",
    "radish",
    "yam",
    "arbi",
    "colocasia",
    "mooli",
    "lahsun",
    "pyaz",
    "onion powder",
    "garlic powder",
    "dehydrated onion",
    "toasted onion flakes",
    "dehydrated onion flakes",
    "dried garlic",
    "potato starch",
}
DAIRY = {"butter", "milk fat", "ghee", "khoya", "cream", "dairy"}
PLAIN = {
    "water",
    "carbonated water",
    "salt",
    "iodised salt",
    "black salt",
    "common salt",
    "rice",
    "rice flour",
    "roasted rice",
    "oats",
    "rolled oats",
    "rolled oats flakes",
    "whole grain rolled oats",
    "corn",
    "corn flour",
    "jowar",
    "sugarcane fibre",
    "coconut milk",
    "cocoa butter",
    "cocoa powder",
    "cocoa solids",
    "coconut oil",
    "coffee beans",
    "dates",
    "wet dates",
    "chia seeds",
    "cinnamon",
    "nutmeg",
    "turmeric",
    "chilli",
    "mustard",
    "clove",
    "clove powder",
    "bengal gram flour",
    "cardamom",
    "tapioca starch",
    "sugar",
    "cane sugar",
    "jaggery",
    "sunflower oil",
    "palm oil",
    "rice bran oil",
    "vegetable oil",
    "edible vegetable oil",
    "honey",
    "ginger",
    "ginger powder",
    "yeast",
    "cumin",
    "black pepper",
    "eggplant",
}
LEXICON = {key: set(words.split("|")) for key, words in GROUPS.items()}
LEXICON["gluten"].update(LEXICON["wheat"])
SIMPLE = PLAIN | DAIRY | ROOTS | ANIMAL | set().union(*LEXICON.values())
EXTRA = SIMPLE - set(NAMES.values())


def term(raw: str) -> str:
    key = name_key(raw)
    return NAMES.get(key, key)


def expand(base: Interpretation) -> Interpretation:
    rows = []
    for o in base.observations:
        if o.rule == "unmatched text" and o.normalized in EXTRA and name_key(o.raw) == o.normalized:
            o = o.model_copy(
                update={"canonical_id": o.normalized.replace(" ", "_"), "rule": "exact overlay", "unresolved": False}
            )
        rows.append(o)
    return base.model_copy(update={"observations": rows, "vocabulary_version": VERSION})


def declarations(text: str | None) -> Interpretation:
    return expand(interpret(text))
