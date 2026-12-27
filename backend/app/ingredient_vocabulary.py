"""Local lexical keys, not SIID entries. See docs/phase-2c1-review.md for sources."""

import json
import re
import unicodedata
from pathlib import Path

VERSION = "0.1.0"

# Only identifiers and ambiguity hints are consumed, never risk, penalties or health notes.
_TABLE = Path(__file__).parent / "scoring" / "data" / "additives.json"
ADDITIVES = {r["code"]: r.get("animal") for r in json.loads(_TABLE.read_text(encoding="utf8"))["additives"]}


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).casefold()
    return " ".join(re.sub(r"[‐‑‒–—−_-]", " ", text).strip(" .:;*").split())


# Exact phrases. Avoid stems, substring matches and general plural stripping.
_NAMES = """
water|aqua
carbonated water
sugar|sugars
refined sugar
sugar syrup
invert sugar syrup
cane sugar
added sugar|added sugars
sugarcane fibre|sugarcane fiber|sugar cane fibre|sugar cane fiber
invert sugar
invert syrup
liquid glucose
glucose syrup
corn syrup
dextrose
sucrose
fructose
jaggery
honey
malt extract
maltodextrin
salt
iodised salt|iodized salt
black salt
common salt|edible common salt
egg|eggs
mayonnaise
milk
lactose
dairy
milk solids
milk powder
skimmed milk powder|skim milk powder
whole milk powder
coconut milk
soy milk|soya milk
almond milk
butter|dairy butter
cocoa butter
cocoa solids
cocoa powder
chocolate chips|chocolate chip
dark chocolate chips
white chocolate chips
wheat
wheat gluten
gluten
wheat flour
refined wheat flour|maida
whole wheat flour|whole wheat atta
whole wheat
corn flour
starch
potato|potatoes
dried potato
tomato paste
soya flour|soy flour
semolina|suji|sooji
carrot|carrots
garlic
onion
black pepper
cumin
cumin powder
mango pulp
roasted peanuts|roasted peanut
multigrain flour blend
whole grain rolled oats
dietary fibre|dietary fiber
protein blend
dark compound
noodles
cookies|cookie
rice
rice flour
oats|oat
jowar
peanut|peanuts|groundnut|groundnuts|moongphali
almond|almonds|badam
cashew|cashews|kaju
soy|soya|soybean|soybeans
sesame|sesame seeds
rice bran oil
vegetable oil|vegetable oils
vegetable fat|vegetable fats
edible vegetable oil|edible vegetable oils
refined palm oil
edible oil
refined soybean oil|refined soya bean oil
sunflower oil
palm oil
palm olein|palmolein
caffeine
fruit content
citric acid
xanthan gum
baking soda
lecithin
sunflower lecithin
soy lecithin|soya lecithin
onion powder
garlic powder
coriander powder
turmeric powder
ginger powder
red chilli powder|red chili powder
vanaspati
"""
NAMES = {alias: line.split("|")[0] for line in _NAMES.strip().splitlines() for alias in line.split("|")}
AMBIGUOUS = {
    "oil",
    "fat",
    "nuts",
    "spices",
    "seasoning",
    "mixed spices",
    "flavour",
    "natural flavour",
    "artificial flavour",
    "nature identical flavour",
    "flavouring substances",
    "natural flavouring substances",
    "nature identical flavouring substances",
    "artificial flavouring substances",
    "edible fat",
}
ROLES = re.compile(
    r"(?:(?:permitted|natural|added|artificial) )*(?:colou?rs?|emulsifiers?|raising agents?|"
    r"acidity regulators?|thickeners?|stabili[sz]ers?|preservatives?|antioxidants?|sweeteners?|"
    r"humectants?|sequestrants?|flavou?r enhancers?|anti ?caking agents?|leavening agents?|additives?)"
)


def name_key(text: str) -> str:
    return re.sub(r"\bflavou?rs?\b", "flavour", normalize(text))
