"""Descriptive evidence and a separate, non-enforcing pilot decision."""

from .models import Assessment, CoreState, DataStatus, Eligibility, Evidence, Product, ScoreResult
from .plausibility import CORE
from .scoring.additives import lookup, normalize_code


def _claims(values: list[str]) -> list[str] | None:
    return [v.strip() for v in values if v.strip()] or None


def describe_evidence(product: Product, score: ScoreResult) -> Evidence:
    """Examine the same sanitised record and additive codes used for scoring."""
    core: dict[str, CoreState] = {}
    for name in CORE:
        value = getattr(product.nutriments, name)
        if value is None:
            core[name] = product._core_flags.get(name, "missing")
        else:
            core[name] = "zero" if value == 0 else "available"

    unknown, unresolved, animal = [], [], []
    for fact in score.additives:
        row = lookup(fact.code)
        if row is None:
            unknown.append(fact.code)
        # Legacy AdditiveFact defaults to "no" even for unknown codes.
        origin = row.get("animal") if row else None
        if origin == "yes":
            animal.append(fact.code)
        elif origin != "no":
            unresolved.append(fact.code)
    for raw in product.additives:
        code = raw.strip()
        if code and normalize_code(code) is None and code not in unknown:
            unknown.append(code)
            unresolved.append(code)

    labels = _claims(product.labels)
    allergens = _claims(product.allergens)
    vegetarian = any(label.casefold() == "vegetarian" for label in labels or [])
    return Evidence(
        nutrition_rating="calculated" if score.score is not None else "unrated",
        core=core,
        missing_core=[k for k, v in core.items() if v == "missing"],
        ingredient_text="available" if (product.ingredients_text or "").strip() else "missing",
        unknown_additive_codes=unknown,
        unresolved_additive_origins=unresolved,
        inferred_animal_additives=animal,
        source_labels=labels,
        vegetarian_claim="claimed" if vegetarian else "unknown",
        allergen_evidence="reported" if allergens else "unknown",
        reported_allergens=allergens,
        reported_traces=_claims(product.traces),
        provenance=product.status,
        source_version=product._source_version,
        human_verification="record_marked_verified" if product.status is DataStatus.verified else "unknown",
    )


def eligibility(evidence: Evidence) -> Eligibility:
    if any(v in {"invalid", "contradictory", "withheld"} for v in evidence.core.values()):
        return "unknown"
    if len(evidence.missing_core) >= 2:
        return "unknown"
    if evidence.missing_core:
        return "partial_nutrition"
    if evidence.ingredient_text == "missing":
        return "provisional_nutrition"
    return "eligible"


def assess(product: Product, score: ScoreResult) -> tuple[Evidence, Assessment]:
    evidence = describe_evidence(product, score)
    state = eligibility(evidence)
    return evidence, Assessment(state=state, composite_eligible=state == "eligible")
