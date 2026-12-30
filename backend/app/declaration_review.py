"""Opt-in projection. Private history and CLI models never go directly on the wire."""

import re

from pydantic import BaseModel

from .declaration_recovery import PREVIEW, recover
from .declaration_terms import declarations
from .dietary_shadow import Allergen, Diet, Signal, assess_parsed
from .history import Event
from .ingredient_interpretation import Observation
from .models import Product, ProductResult

REVIEW_POLICY = "declarations-0.1.1"
_UNCERTAIN = re.compile(
    r"\b(?:no|not|free|without|avoid|may|might|traces?|facility|factory|equipment|handles?|"
    r"processed|packed|manufactured|allerg\w*|nutrition\w*|contains?|less|reduced|low|zero)\b",
    re.IGNORECASE,
)
_DAMAGED = re.compile(r"(?:\bmilk\s*&\s*(edible lactose)\s*\]|,\s*(lactose)\s*\)\s*(?=\.|$))", re.IGNORECASE)


def review_assessment(product: Product, history=(), *, policy=REVIEW_POLICY):
    """Recover two bounded list forms without repairing or deleting a damaged parent."""
    parsed = declarations(product.ingredients_text)
    text = parsed.original_text or ""
    rows = []
    positions = {}
    for o in parsed.observations:
        positions[o.order] = len(rows)
        rows.append(o.model_copy(update={"order": len(rows), "parent": positions.get(o.parent)}))
        if o.rule != "unbalanced brackets" or "lactose" not in o.raw.casefold():
            continue
        # No scope inheritance from damaged brackets. Require a preceding ingredient
        # list and reject any preceding precaution, negation or nutrition header.
        for match in _DAMAGED.finditer(text, max(0, text.rfind(",", 0, o.start))):
            start, end = match.span(1 if match[1] else 2)
            if not o.start <= start < end <= o.end:
                continue
            if _UNCERTAIN.search(text[:end]) or text[:start].count(",") < 2:
                continue
            if match[1] and (
                not o.raw.casefold().startswith("milk products (") or not text[match.end() :].lstrip().startswith(",")
            ):
                continue
            if match[2] and (
                o.raw.casefold() != "lactose)" or not re.search(r"\bcocoa solids,\s*$", text[:start], re.IGNORECASE)
            ):
                continue
            rows.append(
                Observation(
                    order=len(rows),
                    parent=None,
                    start=start,
                    end=end,
                    raw=text[start:end],
                    normalized="lactose",
                    canonical_id="lactose",
                    context="direct",
                    rule="explicit lactose in damaged list",
                )
            )
    if policy == PREVIEW:
        rows.extend(recover(text, len(rows)))
    result = assess_parsed(product, tuple(history), parsed.model_copy(update={"observations": rows}))
    result.policy_version = PREVIEW if policy == PREVIEW else REVIEW_POLICY
    return result


class Source(BaseModel):
    scope: str
    source: str
    verification: str
    disputed: bool
    matches_record: bool
    review_source: str | None


class Ingredients(BaseModel):
    schema_version: str
    vocabulary_version: str
    original_text: str | None
    observations: list[Observation]


class Review(BaseModel):
    barcode: str
    schema_version: str
    policy_version: str
    mode: str
    ingredients: Ingredients
    signals: list[Signal]
    provenance: list[Source]
    missing_ingredients: bool
    missing_allergens: bool
    diets: dict[str, Diet]
    allergens: dict[str, Allergen]


class ReviewResult(ProductResult):
    declaration_review: Review


def with_review(result: ProductResult, history: list[Event], *, policy=None) -> ProductResult:
    product = result.product
    # Guard the optional parser on unusually long or fragmented imported text.
    if len(product.ingredients_text or "") > 8192:
        return result
    if policy not in (None, REVIEW_POLICY, PREVIEW):
        return result
    data = review_assessment(product, history, policy=policy)
    if len(data.signals) > 512 or len(data.provenance) > 64:
        return result
    review = Review(
        barcode=product.barcode,
        schema_version=data.schema_version,
        policy_version=data.policy_version,
        mode=data.mode,
        ingredients=Ingredients.model_validate(data.ingredients, from_attributes=True),
        signals=data.signals,
        provenance=[Source.model_validate(e, from_attributes=True) for e in data.provenance],
        missing_ingredients=data.missing_ingredients,
        missing_allergens=data.missing_allergens,
        diets=data.diets,
        allergens=data.allergens,
    )
    return ReviewResult(**result.model_dump(), declaration_review=review)
