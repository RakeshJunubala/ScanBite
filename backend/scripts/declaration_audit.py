"""Reproduce term frequencies and differing text-only matches on an isolated snapshot."""

import re
from collections import Counter, defaultdict

from app.declaration_terms import ANIMAL, DAIRY, EXTRA, LEXICON, ROOTS, expand
from app.ingredient_interpretation import interpret
from app.scoring.additives import _BARE_RE, _PREFIXED_RE, extract_codes, lookup, normalize_code

RELEVANT = set().union(*LEXICON.values(), ANIMAL, DAIRY, ROOTS)
REVIEWED = {"19010588", "19017198", "19017648", "2000000000015", "7622202030819"}
WATCH = re.compile(
    r"\b(milk|lactose|dairy|whey|nuts?|gluten|wheat|soy\w*|egg\w*|sesame|peanuts?|flavour\w*|gelatin\w*|lecithin|ginger|garlic|onion|fish|meat|chicken|animal|butter|honey)\b"
)


def gap(o):
    if o.additive_status:
        return "unsupported additive" if o.additive_id else "code syntax"
    if o.normalized in {"lodised salt", "lodized salt", "palmolein oil", "refined palmolein oil"}:
        return "possible spelling or alias"
    if o.rule not in {"unmatched text", "ambiguous name"} or o.normalized in {
        "quot",
        "i",
        "allergen information",
        "allergen advice",
        "no",
    }:
        return "boundary or syntax"
    if o.normalized in EXTRA:
        return "candidate exact name"
    return "identity unresolved"


def discrepancy(product, obs):
    raw = product.ingredients_text or ""
    old = extract_codes(raw)
    new = sorted({o.additive_id for o in obs if o.additive_id})
    if set(old) == set(new):
        return None
    removed = sorted(set(old) - set(new))
    added = sorted(set(new) - set(old))
    spans = []
    prefixed = set()
    for pattern, rule in ((_PREFIXED_RE, "legacy prefix"), (_BARE_RE, "legacy bare table match")):
        for m in pattern.finditer(raw):
            code = normalize_code(m[1])
            if code not in removed or (pattern == _BARE_RE and not lookup(code)):
                continue
            if m.span(1) in prefixed:
                continue
            if pattern == _PREFIXED_RE:
                prefixed.add(m.span(1))
            region = next((o for o in reversed(obs) if o.start <= m.start(1) and o.end >= m.end(1)), None)
            if region and region.rule == "unbalanced brackets":
                why = "malformed group"
            elif region and region.additive_id:
                why = "suffix or subclass"
            elif pattern == _PREFIXED_RE:
                why = "embedded prefix"
            else:
                why = "bare number or unrecognized role"
            spans.append(
                {
                    "code": code,
                    "start": m.start(),
                    "end": m.end(),
                    "raw": m[0],
                    "rule": rule,
                    "shadow_rule": region.rule if region else None,
                    "category": why,
                }
            )
    for o in obs:
        if o.additive_id in added:
            why = (
                "suffix or subclass"
                if re.search(r"\d\s+[a-i]", o.normalized + " " + o.raw.lower())
                else "role or normalized identifier"
            )
            spans.append(
                {"code": o.additive_id, "start": o.start, "end": o.end, "raw": o.raw, "rule": o.rule, "category": why}
            )
    assert {s["code"] for s in spans} == set(added + removed)
    return {
        "barcode": product.barcode,
        "name": product.name,
        "ingredients": raw,
        "legacy": old,
        "shadow": new,
        "added": added,
        "removed": removed,
        "spans": spans,
        "categories": sorted({s["category"] for s in spans}),
        "review": "sample inspected, open" if product.barcode in REVIEWED else "open",
        "dietary": "Check origin and declared sources for "
        + ", ".join(added + removed)
        + ". No allergen decision from codes.",
        "scoring": "Recheck tag merge, table fallback, additive adjustments and caps before any change.",
    }


def audit(products):
    gaps = {}
    register = []
    counts = Counter()
    categories = Counter()
    for p in products:
        base = interpret(p.ingredients_text)
        after = expand(base)
        counts["observations"] += len(base.observations)
        counts["products"] += 1
        counts["available"] += bool((p.ingredients_text or "").strip())
        for label, result in (("before", base), ("after", after)):
            unresolved = [o for o in result.observations if o.unresolved]
            counts[label + "_unresolved"] += len(unresolved)
            counts[label + "_affected"] += bool(unresolved)
            counts[label + "_unresolved_codes"] += sum(o.additive_status == "unresolved" for o in unresolved)
        for o, n in zip(base.observations, after.observations, strict=True):
            if not o.unresolved:
                continue
            key = o.normalized
            row = gaps.setdefault(
                key,
                {
                    "term": key,
                    "frequency": 0,
                    "products": set(),
                    "example": o.raw,
                    "barcode": p.barcode,
                    "span": [o.start, o.end],
                    "causes": Counter(),
                    "remaining": 0,
                    "relevance": "review"
                    if key in RELEVANT or WATCH.search(key) or o.additive_status
                    else "unassessed",
                    "origin": "unassessed",
                },
            )
            row["frequency"] += 1
            row["products"].add(p.barcode)
            row["remaining"] += int(n.unresolved)
            row["causes"][gap(o)] += 1
            if o.additive_status or "flavour" in key or key in {"oil", "fat", "gelatin", "gelatine", "rennet"}:
                row["origin"] = "source unresolved" if o.origin == "unknown" else o.origin
                row["relevance"] = "review"
        if record := discrepancy(p, base.observations):
            register.append(record)
            categories.update(record["categories"])
    for row in gaps.values():
        row["products"] = len(row["products"])
    counts["unique_terms"] = len(gaps)
    counts["remaining_terms"] = sum(bool(r["remaining"]) for r in gaps.values())
    counts["differing_products"] = len(register)
    counts["categories"] = dict(categories)
    return dict(counts), sorted(gaps.values(), key=lambda r: (-r["frequency"], r["term"])), register


def summarize(rows, legacy):
    result = defaultdict(dict)
    for product, a in rows:
        group = result["demo" if product.status == "sample" else "real"]
        for diet, items in ((True, a.diets), (False, a.allergens)):
            for key, item in items.items():
                statuses = (
                    ["compatible", "incompatible", "unknown"]
                    if diet
                    else ["contains", "may_contain", "none_declared", "unknown"]
                )
                counts = group.setdefault(key, dict.fromkeys(statuses + ["conflicts", "missing_ingredients"], 0))
                counts[item.status] += 1
                counts["conflicts"] += bool(item.conflicts)
                counts["missing_ingredients"] += a.missing_ingredients
                if diet:
                    counts["origin_uncertainty"] = counts.get("origin_uncertainty", 0) + bool(item.origin_uncertainty)
                old = legacy[product.barcode].get(key)
                if old is None:
                    assert key in {"milk_protein", "wheat"}
                    counts["different"] = None
                    continue
                mapped = (
                    {"warn": "incompatible", "unknown": "unknown", "caution": "unknown"}
                    if diet
                    else {"warn": "contains", "caution": "may_contain", "unknown": "unknown"}
                )[old]
                counts["different"] = counts.get("different", 0) + int(mapped != item.status)
                counts.setdefault("transitions", Counter())[old + " -> " + item.status] += 1
    return dict(result)
