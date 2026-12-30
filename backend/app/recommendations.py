"""Deterministic engineering review. No profile inputs or changes to scoring."""

import json
import re
from collections import Counter, defaultdict
from threading import Lock
from time import perf_counter

from .comparability import POLICY, classify, family
from .models import DataStatus
from .rating import RatingService
from .repository import _decode
from .scoring import METHOD_VERSION

VERSION = "1.0.0"
RANKING = "ranking-1"
KEYS = ("sugars_g", "saturated_fat_g", "sodium_mg", "fibre_g", "protein_g", "energy_kcal")
LIMIT = 12
MAX_BYTES = 160000


def differences(a, b):
    rows = []
    for key in KEYS:
        old, new = getattr(a, key), getattr(b, key)
        if old is None or new is None:
            continue
        delta = round(new - old, 6)
        direction = delta if key in {"fibre_g", "protein_g"} else -delta
        rows.append(
            {
                "key": key,
                "from": old,
                "to": new,
                "delta": delta,
                "percent": round(delta * 100 / old, 2) if old and delta else (0 if old else None),
                "effect": "better" if direction > 0 else "tradeoff" if direction < 0 else "same",
            }
        )
    return rows


def questionable(r):
    # Do not adjudicate label rounding or OCR. Decline the numerical swap.
    return bool(
        (r.evidence.history and r.evidence.history.conflict_status == "unresolved")
        or (
            r.product.nutriments.sodium_mg == 0
            and re.search(r"\bsalt\b", r.product.ingredients_text or "", re.IGNORECASE)
        )
    )


def eligible(r):
    return (
        r.product.status != DataStatus.sample
        and r.score.method_version == METHOD_VERSION
        and not questionable(r)
        and r.score.rating.state == "eligible"
        and not r.score.rating.withheld
        and r.score.score is not None
    )


def order(item):
    candidate = item["candidate"]
    changes = item["changes"]
    return (
        item["relation"] != "direct",
        -(item["points"] or 0),
        -sum(d["effect"] == "better" for d in changes),
        sum(d["effect"] == "tradeoff" for d in changes),
        -len(changes),
        candidate["evidence"]["freshness"] != "scheduled",
        candidate["product"]["barcode"],
    )


class Engine:
    def __init__(self, service: RatingService):
        if not isinstance(service, RatingService):
            raise TypeError("Requires the isolated rating service")
        self.service = service
        self.lock = Lock()
        self.revision = -1

    def index(self):
        with self.lock:
            repo = self.service.repo
            with repo._tx() as cur:
                revision = cur.connection.total_changes
                if revision == self.revision:
                    return self.groups
                products = [
                    (_decode(row), row["score"])
                    for row in cur.execute(
                        "SELECT data,source_version,score FROM products WHERE status!='sample' ORDER BY barcode"
                    )
                ]
            groups = defaultdict(list)
            stored = {}
            for p, number in products:
                stored[p.barcode] = number
                result = self.service.result(p)
                kind = classify(result.product)
                if kind:
                    groups[kind.purpose, kind.basis].append((kind, result, family(result.product)))
            self.groups = groups, stored
            self.revision = revision
            return self.groups

    def evaluate(self, source, minimum=5):
        if minimum not in (1, 5, 10):
            raise ValueError("Unsupported threshold")
        start = perf_counter()
        p = source.product
        kind = classify(p)
        groups, stored = self.index()
        rated = eligible(source) and stored.get(p.barcode) == source.score.score
        excluded = Counter()
        pool = []
        blocked = source.score.score is not None and not rated
        if kind and p.status != DataStatus.sample and not blocked:
            for other, r, group in groups.get((kind.purpose, kind.basis), []):
                if r.product.barcode == p.barcode:
                    continue
                if not eligible(r) or stored.get(r.product.barcode) != r.score.score:
                    excluded["evidence"] += 1
                    continue
                direct = other.subtype == kind.subtype and r.product.category == p.category
                if not rated and not direct:
                    excluded["discovery_scope"] += 1
                    continue
                pool.append((r, other, group, direct))
        selected = perf_counter()
        choices = []
        for r, other, group, direct in pool:
            points = r.score.score - source.score.score if rated else None
            if rated and points < minimum:
                excluded["marginal" if points > 0 else "not_higher"] += 1
                continue
            changes = differences(p.nutriments, r.product.nutriments) if rated else []
            if rated and not any(d["effect"] == "better" for d in changes):
                excluded["no_measured_gain"] += 1
                continue
            if group == family(p):
                excluded["same_family"] += 1
                continue
            payload = r.model_dump(mode="json", exclude={"evidence": {"history"}})
            choices.append(
                {
                    "candidate": payload,
                    "relation": "direct" if direct else "adjacent",
                    "subtype": other.subtype,
                    "points": points,
                    "changes": changes,
                    "group": group,
                    "missing": [k for k in KEYS if not any(d["key"] == k for d in changes)] if rated else [],
                    "limitations": ["verification_unknown", "basis_inferred"]
                    if kind.basis.endswith("dry")
                    else ["verification_unknown"],
                    "family": "unconfirmed",
                    "other_packs": 0,
                }
            )
        distinct = {}
        for item in sorted(choices, key=order):
            key = item.pop("group")
            if key in distinct:
                distinct[key]["other_packs"] += 1
                distinct[key]["family"] = "matching declarations"
                excluded["duplicate"] += 1
            else:
                distinct[key] = item
        # Different declarations stay distinct. Defer repeated brand/name lines
        # within each relation until alternatives from other lines have been offered.
        lines = set()
        ranked = []
        for key, item in distinct.items():
            line = (item["relation"], *key[:2])
            item["repeat_line"] = line in lines
            lines.add(line)
            ranked.append(item)
        ranked.sort(key=lambda x: (x["relation"] != "direct", x["repeat_line"]))
        limited = ranked[:LIMIT]
        adjacent = next((x for x in ranked if x["relation"] == "adjacent"), None)
        if adjacent and adjacent not in limited:
            limited[-1] = adjacent
        excluded["limit"] = len(ranked) - len(limited)
        sent = []
        size = 0
        for item in limited:
            cost = len(json.dumps(item, ensure_ascii=False).encode())
            if size + cost <= MAX_BYTES:
                sent.append(item)
                size += cost
            else:
                excluded["size"] += 1
        state = (
            "insufficient_evidence"
            if blocked
            else "source_unrated"
            if not rated
            else "matches"
            if sent
            else "size_limit"
            if ranked
            else "no_gain"
            if pool
            else "insufficient_evidence"
            if excluded["evidence"]
            else "no_match"
        )
        response = {
            "version": VERSION,
            "policy": POLICY,
            "ranking": RANKING,
            "barcode": p.barcode,
            "source_score": source.score.score if p.status != DataStatus.sample else None,
            "minimum": minimum,
            "basis": kind.basis if kind else None,
            "subtype": kind.subtype if kind else None,
            "purpose": kind.purpose if kind else None,
            "state": state,
            "limited": len(sent) < len(ranked),
            "items": sent,
        }
        return response, dict(excluded), [(selected - start) * 1000, (perf_counter() - selected) * 1000]
