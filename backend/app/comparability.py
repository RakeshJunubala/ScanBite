"""Bounded catalogue rules. Unknown evidence never falls back to category alone."""

import re
from dataclasses import dataclass

POLICY = "comparability-1"


@dataclass(frozen=True)
class Kind:
    subtype: str
    purpose: str
    basis: str


def clean(text):
    return " ".join(re.findall(r"\w+", (text or "").casefold()))


def classify(p):
    name = clean(p.name)
    ing = clean(p.ingredients_text)
    cat = p.category
    kcal = p.nutriments.energy_kcal
    if not name or not cat:
        return None
    if p.is_drink:
        if cat not in {"soft-drinks", "drinks"} or not re.search(r"\bcarbonated (?:water|beverage)", ing):
            return None
        if re.search(r"powder|concentrate|syrup|energy drink|mixer", name):
            return None
        for subtype, pattern in [
            ("Citrus soda", r"sprite|limca|lemon|mountain dew|mirinda|fanta"),
            ("Cola", r"\b(?:cola|coke|pepsi|thumb?s ?up)\b"),
        ]:
            if re.search(pattern, name) and "company" not in name:
                return Kind(subtype, "Carbonated drink", "100 ml")
        return None
    if cat in {"instant-noodles", "pasta", "breakfast-cereals"}:
        # No structured as-prepared basis. Require dry-form cues and reject
        # contradictory text or low energy density instead of converting servings.
        text = clean(" ".join([p.name, *p.category_tags, p.ingredients_text or ""]))
        if re.search(
            r"\b(prepared|cooked|ready to eat|ready meal|reconstituted|after cooking|as served|fresh pasta|wet noodles)\b",
            text,
        ):
            return None
        if kcal is None or kcal < 250:
            return None
        if cat == "instant-noodles":
            if not re.search(r"noodle|ramen|yippee", name + " " + ing[:60]) or not re.search(
                r"wheat|flour|millet|noodle", ing
            ):
                return None
            if "hakka" in name:
                if not re.search("masala|seasoning|tastemaker", ing + " " + name):
                    return None
                return Kind("Seasoned Hakka noodles", "Seasoned noodles", "100 g dry")
            if re.search(r"instant|minute|masala|ramen|yippee|seasoning|tastemaker", text):
                return Kind("Instant noodles", "Seasoned noodles", "100 g dry")
            return None
        if cat == "pasta":
            if re.search(r"sauce|soup|salad", name) or not re.search("semolina|wheat|flour|multigrain", ing):
                return None
            if re.search("pazzta|tastemaker|seasoning|masala|cheese", text):
                return Kind("Seasoned pasta kit", "Pasta kit", "100 g dry")
            if re.search("pasta|fusilli|penne|macaroni|spirali", name):
                return Kind("Plain dry pasta", "Plain pasta", "100 g dry")
            return None
        if "pancake mix" in name:
            return Kind("Pancake mix", "Pancake mix", "100 g dry")
        if "mix" in name or "bar" in name and "yoga bar" not in name:
            return None
        if "muesli" in name:
            return Kind("Muesli", "Ready cereal", "100 g dry")
        if "corn flakes" in name:
            return Kind("Corn flakes", "Ready cereal", "100 g dry")
        if "chocos" in name or "choco fills" in name:
            return Kind("Chocolate cereal", "Ready cereal", "100 g dry")
        if re.search(r"\boats\b", name) and not re.search("masala|instant|protein|chocolate", name):
            return Kind("Plain oats", "Plain oats", "100 g dry")
        return None
    if re.search(r"\b(powder|mix|soup|beverage|drink|shake|syrup)\b", name):
        return None
    if cat == "biscuits":
        if re.search(r"wafer|choco pie|cracker|chips|chilli|kitkat", name):
            return None
        if re.search("bourbon|oreo|choco fills", name):
            return Kind("Filled chocolate biscuit", "Sweet biscuit", "100 g")
        if re.search("cookie|hide seek|digestive|marie|parle g|milk bikis|doodh biscuit", name):
            if re.search("choco|cocoa|hide seek", name):
                return Kind("Chocolate cookie", "Sweet biscuit", "100 g")
            if re.search("cashew|badam|hazelnut", name):
                return Kind("Nut cookie", "Sweet biscuit", "100 g")
            if "digestive" in name:
                return Kind("Digestive biscuit", "Sweet biscuit", "100 g")
            if "cookie" in name:
                return Kind("Plain or fruit cookie", "Sweet biscuit", "100 g")
            return Kind("Tea biscuit", "Sweet biscuit", "100 g")
    if cat == "sauces":
        if re.search(r"\b(mayonnaise|mayo)\b", name):
            return Kind("Mayonnaise", "Mayonnaise", "100 g")
        if "ketchup" in name and ("tomato" in name or "tomato" in ing):
            return Kind("Tomato ketchup", "Tomato ketchup", "100 g")
    if cat == "snacks":
        if re.search("banana|plantain", name) and "chip" in name:
            return Kind("Banana chips", "Savoury chips", "100 g")
        if re.search(r"chips|wafers|crunche[mx]", name) and re.match(r"(?:ingredients )?potato(?:es)?\b", ing):
            return Kind("Potato chips", "Savoury chips", "100 g")
        if "bhujia" in name and not re.search("nut|shing", name):
            return Kind("Bhujia", "Bhujia", "100 g")
    if cat == "dairy":
        for key, pattern in [
            ("Butter", r"\bbutter$"),
            ("Cheese slices", "cheese slices"),
            ("Paneer", r"\bpaneer\b"),
            ("Plain yogurt", r"plain yog|plain curd"),
        ]:
            if re.search(pattern, name):
                return Kind(key, key, "100 g")
    if cat == "nut-butters" and "peanut butter" in name:
        kind = "Chocolate peanut butter" if "chocolate" in name else "Peanut butter"
        return Kind(kind, "Peanut spread", "100 g")
    return None


def family(p):
    # Preserve flavour terms and formulation differences, ignoring pack tokens only.
    name = re.sub(r"\b(?:pack of \d+|\d+\s*x\s*)?\d+\s*(?:kg|g|gm|grams?|ml|litres?)\b", " ", clean(p.name))
    name = " ".join(name.split())
    if not clean(p.brand) or not name or not p.ingredients_text:
        return ("barcode", p.barcode)
    brand = clean(p.brand)
    declaration = " ".join(p.ingredients_text.casefold().split())
    facts = p.nutriments.model_dump_json()
    # Group the spelling variants for ordering only if formulation data differs.
    if brand in {"hellman s", "hellmann s"} and name.removeprefix(brand + " ") == "real mayonnaise":
        brand, name = "hellmann s", "real mayonnaise"
    return (brand, name, declaration, facts)
