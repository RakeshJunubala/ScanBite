"""Local all-category declaration analysis. No user inputs, I/O or nutrition dependencies."""

import re
from typing import Literal

from pydantic import BaseModel

from .declaration_terms import ANIMAL, DAIRY, LEXICON, ROOTS, SIMPLE, declarations, term
from .history import Event
from .ingredient_interpretation import Interpretation
from .models import Product

POLICY = "declarations-0.1.0"
DIETS = ("vegetarian", "vegan", "eggetarian", "jain")
TRACE = {"may_contain", "cross_contact"}
FACILITY = re.compile(
    r"(?:allergy advice:\s*)?(?:this product (?:was|is) )?(?:manufactured|made|produced|processed|packed) "
    r"(?:in|on) [^.;\n]*?\b(?:handling|handles|processing|processes|uses|used for)\s+",
    re.IGNORECASE,
)
NEG = {
    "dairy": "milk_protein",
    "milk": "milk_protein",
    "gluten": "gluten",
    "lactose": "lactose",
    "egg": "egg",
    "peanut": "peanut",
    "tree nuts": "treenut",
    "soy": "soy",
    "sesame": "sesame",
    "wheat": "wheat",
}
CLAIMS = {
    "vegetarian": {"vegetarian", "vegan", "jain"},
    "vegan": {"vegan"},
    "eggetarian": {"eggetarian", "vegetarian", "vegan", "jain"},
    "jain": {"jain"},
}


class Evidence(BaseModel):
    scope: str
    source: str
    verification: str = "unreviewed"
    reference: str | None = None
    disputed: bool = False
    matches_record: bool = True
    review_source: str | None = None


class Signal(BaseModel):
    scope: str
    raw: str
    identity: str
    kind: str
    observation: int | None = None
    origin: str = "unknown"


class Diet(BaseModel):
    status: Literal["compatible", "incompatible", "unknown"]
    reason: str
    support: list[int]
    claims: list[int]
    conflicts: list[int]
    origin_uncertainty: list[int]
    unresolved: list[int]
    limitations: list[str]


class Allergen(BaseModel):
    status: Literal["contains", "may_contain", "none_declared", "unknown"]
    reason: str
    direct: list[int]
    declared: list[int]
    traces: list[int]
    facility: list[int]
    negatives: list[int]
    conflicts: list[int]
    limitations: list[str]


class Assessment(BaseModel):
    schema_version: Literal["1.0.0"] = "1.0.0"
    mode: Literal["shadow"] = "shadow"
    policy_version: str = POLICY
    ingredients: Interpretation
    provenance: list[Evidence]
    signals: list[Signal]
    missing_ingredients: bool
    missing_allergens: bool
    diets: dict[str, Diet]
    allergens: dict[str, Allergen]


def provenance(product, history):
    retired = {e.supersedes for e in history if e.barcode == product.barcode}
    active = [e for e in history if e.barcode == product.barcode and e.event_id not in retired]
    reviews = {(e.target, e.scope): e for e in active if e.target}
    result = []
    for scope, value in (
        ("ingredients", product.ingredients_text),
        ("allergens", product.allergens),
        ("traces", product.traces),
        ("dietary", product.labels),
        ("additives", product.additives),
    ):
        observations = [e for e in active if e.scope == scope and e.event_type == "observation"]
        different = any(e.payload != value for e in observations)
        if value and not any(e.payload == value for e in observations):
            source = product.status.value if product.status in {"sample", "community"} else "unattributed"
            result.append(Evidence(scope=scope, source=source, disputed=different))
        for e in observations:
            review = reviews.get((e.event_id, scope))
            status = review.verification if review else "unreviewed"
            result.append(
                Evidence(
                    scope=scope,
                    source=e.source_type,
                    verification=status,
                    reference=str(e.event_id),
                    review_source=review.source_type if review else None,
                    matches_record=e.payload == value,
                    disputed=different or status in {"rejected", "disputed"},
                )
            )
    return result


def signals(product, parsed):
    # Re-scope a facility list if the legacy interpreter missed "handling".
    text = parsed.original_text or ""
    facility_until = -1
    negative_end = None
    for o in parsed.observations:
        kind = o.context
        name = o.normalized
        if name.startswith("taste maker : "):
            name = term(name.removeprefix("taste maker : "))
        if match := FACILITY.match(o.raw):
            name = term(o.raw[match.end() :])
            end = re.search(r"[.;\n]", text[o.end :])
            facility_until = o.end + end.start() if end else len(text)
        if o.start < facility_until and kind not in {"contains", "may_contain", "negated"}:
            kind = "cross_contact"
        if kind in TRACE and name.startswith("/or "):
            name = term(name[4:])
        # The base parser splits "No milk and egg" at the conjunction.
        # Never carry this scope through a comma, stop, or explicit new header.
        continued = (
            negative_end is not None and text[negative_end : o.start].strip().casefold() == "and" and kind == "direct"
        )
        if continued:
            kind = "negated"
        negative_end = o.end if continued or (kind == "negated" and o.raw.lower().startswith("no ")) else None
        if o.rule == "unmatched text" and name == "eggetarian":
            kind = "dietary_claim"
        if name.endswith(" free") and name[:-5] in NEG:
            name, kind = name[:-5], "negated"
        if kind in {"direct", "compound", "contains", *TRACE} and name.startswith("mayonnaise with "):
            child = term(name.removeprefix("mayonnaise with "))
            if child in SIMPLE:
                yield Signal(scope="ingredients", raw=o.raw, identity=child, kind=kind, observation=o.order)
        if o.origin_basis and o.origin_basis.startswith("declared from "):
            yield Signal(
                scope="ingredients",
                raw=o.raw,
                identity=o.origin_basis.split()[-1],
                kind=kind,
                observation=o.order,
                origin=o.origin,
            )
        yield Signal(scope="ingredients", raw=o.raw, identity=name, kind=kind, observation=o.order, origin=o.origin)
    for scope, values, kind in (
        ("allergens", product.allergens, "contains"),
        ("traces", product.traces, "may_contain"),
        ("dietary", product.labels, "dietary_claim"),
        ("additives", product.additives, "additive_tag"),
    ):
        for raw in values:
            name = term(raw)
            context = kind
            if scope in {"traces", "allergens"}:
                if name.startswith("may contain"):
                    context = "may_contain"
                name = term(re.sub(r"^(?:may contains?(?: traces of)?|contains?|traces of) ", "", name))
            if scope == "dietary":
                if name == "eggless":
                    name, context = "egg", "negated"
                elif name.startswith("no ") and name[3:] in NEG:
                    name, context = name[3:], "negated"
                elif name.endswith(" free") and name[:-5] in NEG:
                    name, context = name[:-5], "negated"
            yield Signal(scope=scope, raw=raw, identity=name, kind=context)


def allergen(key, items, limits):
    hits = {k: [] for k in ("direct", "declared", "traces", "facility", "negatives")}
    for i, s in enumerate(items):
        if s.kind == "negated":
            if NEG.get(s.identity) == key or (s.identity not in NEG and s.identity in LEXICON[key]):
                hits["negatives"].append(i)
        elif s.kind not in {"unresolved", "dietary_claim", "additive_tag"} and s.identity in LEXICON[key]:
            group = {"contains": "declared", "may_contain": "traces", "cross_contact": "facility"}.get(s.kind, "direct")
            hits[group].append(i)
    positives = hits["direct"] + hits["declared"]
    negatives = hits["negatives"]
    conflicts = positives + negatives if positives and negatives else []
    notes = limits.copy()
    if key == "lactose" and any(s.identity in LEXICON["milk_protein"] | DAIRY and s.kind != "negated" for s in items):
        notes.append("Milk wording cannot determine lactose content.")
    if key == "milk_protein" and any(s.identity in DAIRY | {"lactose"} for s in items):
        notes.append("Dairy derivatives require separate protein evidence.")
    if positives:
        status, reason = "contains", "Listed in the ingredients or reported allergen declaration."
    elif hits["traces"] or hits["facility"]:
        status, reason = "may_contain", "Possible exposure is reported separately from ingredient presence."
    elif notes or negatives:
        status, reason = "unknown", "The available information cannot establish absence."
    else:
        status, reason = "none_declared", "No match in the available declarations. This cannot establish safety."
    if conflicts:
        reason += " A negative claim conflicts with the positive declaration."
    return Allergen(status=status, reason=reason, conflicts=conflicts, limitations=notes, **hits)


def diet(key, items, unresolved, origins, limitations):
    avoid = ANIMAL.copy()
    if key != "eggetarian":
        avoid.update(LEXICON["egg"])
    if key == "vegan":
        avoid.update(DAIRY | LEXICON["milk_protein"] | {"honey"})
    if key == "jain":
        avoid.update(ROOTS | {"honey"})
    claims = [i for i, s in enumerate(items) if s.kind == "dietary_claim" and s.identity in CLAIMS[key]]
    contrary = [
        i
        for i, s in enumerate(items)
        if s.kind == "dietary_claim" and s.identity == "non vegetarian" and key != "eggetarian"
    ]
    direct = [i for i, s in enumerate(items) if s.kind in {"direct", "processing_claim", "compound", "contains"}]
    bad = [i for i in direct if items[i].identity in avoid]
    notes = limitations.copy()
    if key == "jain" and any(items[i].identity in {"ginger", "ginger powder"} for i in direct):
        notes.append("Ginger practice varies.")
    if any(items[i].identity not in SIMPLE for i in direct):
        notes.append("Some declarations fall outside the reviewed profile vocabulary.")
    conflicts = (claims + bad + contrary) if claims and (bad or contrary) else []
    if bad:
        status, reason = (
            "incompatible",
            "Excluded by this profile based on " + ", ".join(sorted({items[i].identity for i in bad})) + ".",
        )
    elif notes or origins or unresolved or contrary or not direct:
        status, reason = "unknown", "Available ingredients, sources or claims do not resolve this profile."
    else:
        status, reason = "compatible", "The listed ingredients fit this limited definition. Check the package."
    if conflicts:
        reason += " Source claims disagree with other evidence."
    return Diet(
        status=status,
        reason=reason,
        support=bad or direct,
        claims=claims + contrary,
        conflicts=conflicts,
        origin_uncertainty=origins,
        unresolved=unresolved,
        limitations=notes,
    )


def assess(product: Product, history: tuple[Event, ...] = ()) -> Assessment:
    return assess_parsed(product, history, declarations(product.ingredients_text))


def assess_parsed(product: Product, history: tuple[Event, ...], parsed: Interpretation) -> Assessment:
    sources = provenance(product, history)
    items = list(signals(product, parsed))
    unresolved = [
        i for i, s in enumerate(items) if s.observation is not None and parsed.observations[s.observation].unresolved
    ]
    origins = [
        i
        for i, s in enumerate(items)
        if s.kind not in TRACE | {"negated", "dietary_claim"}
        and (
            s.kind == "additive_tag"
            or (
                s.observation is not None
                and parsed.observations[s.observation].additive_status
                and s.origin in {"unknown", "multiple_possible"}
            )
            or "flavour" in s.identity
            or s.identity in {"lecithin", "fat", "oil", "gelatin", "gelatine", "mayonnaise", "rennet", "lactose"}
        )
    ]
    missing = not (product.ingredients_text or "").strip()
    absent = not any(s.kind == "contains" and any(s.identity in group for group in LEXICON.values()) for s in items)
    limits = []
    if missing or not any(s.kind in {"direct", "compound", "processing_claim"} for s in items):
        limits.append("Ingredient list missing or insufficient.")
    if any(e.disputed for e in sources):
        limits.append("Conflicting or disputed source evidence.")
    if any(s.scope in {"allergens", "traces"} and s.identity not in SIMPLE for s in items):
        limits.append("Unmapped allergen or trace tag.")
    diets = {key: diet(key, items, unresolved, origins, limits) for key in DIETS}
    if absent:
        limits.append("No recognized explicit allergen declaration.")
    if (
        unresolved
        or origins
        or any(
            s.kind in {"direct", "compound", "processing_claim", "contains"} and s.identity not in SIMPLE for s in items
        )
    ):
        limits.append("Unresolved declaration or origin.")
    return Assessment(
        ingredients=parsed,
        signals=items,
        provenance=sources,
        missing_ingredients=missing,
        missing_allergens=absent,
        diets=diets,
        allergens={k: allergen(k, items, limits) for k in LEXICON},
    )
