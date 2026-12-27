"""Shadow-only interpretation of one declaration. No database access or scoring."""

from __future__ import annotations

import re
from collections.abc import Iterator
from typing import Literal

from pydantic import BaseModel

from .ingredient_vocabulary import ADDITIVES, AMBIGUOUS, NAMES, ROLES, VERSION, name_key, normalize

SCHEMA_VERSION = "1.0.0"
Context = Literal[
    "direct",
    "compound",
    "contains",
    "may_contain",
    "cross_contact",
    "negated",
    "dietary_claim",
    "processing_claim",
    "unresolved",
]


class Quantity(BaseModel):
    value: float
    unit: Literal["%", "g", "mg", "ml"]
    basis: Literal["product", "unknown"]
    raw: str


class Observation(BaseModel):
    order: int
    parent: int | None
    start: int
    end: int
    raw: str
    normalized: str
    canonical_id: str | None = None
    additive_id: str | None = None
    additive_status: Literal["recognized", "unresolved"] | None = None
    context: Context
    quantity: Quantity | None = None
    origin: Literal["plant", "animal", "multiple_possible", "unknown"] = "unknown"
    origin_basis: str | None = None
    processing: Literal["hydrogenated", "partially_hydrogenated", "non_hydrogenated"] | None = None
    rule: str
    unresolved: bool = False


class Interpretation(BaseModel):
    schema_version: str = SCHEMA_VERSION
    vocabulary_version: str = VERSION
    mode: Literal["shadow"] = "shadow"
    original_text: str | None
    evidence_reference: str | None = None
    observations: list[Observation]


# Single-code-point translations keep offsets valid. NFKC is only applied to sliced names.
_TRANSLATE = str.maketrans("（），；：［］％。", "(),;:[]%.")
_PAIRS = {"(": ")", "[": "]", "{": "}"}
_SEPARATOR = re.compile(r"[,;&\n]|\.(?!\d)|\band\b", re.IGNORECASE)
_BOUNDARY = re.compile(r"\s+(?=contains\b|may contain\b|allergen (?:advice|information)\s*:)", re.IGNORECASE)
_ADVICE = re.compile(r"allergen (?:advice|information)\s*:\s*", re.IGNORECASE)
_CLAUSES = [
    ("unresolved", r"nutrition(?:al)?(?: facts| information| values)?|serving size|per 100 (?:g|ml)|daily value"),
    (
        "cross_contact",
        (
            r"(?:this product (?:was|is) )?(?:manufactured|produced|processed|packed|made)\s+(?:in|on)\b"
            r".*?\b(?:handles?|processes|processing|used for|process|with)\b(?: products? containing)?"
        ),
    ),
    ("may_contain", r"may\s+contain(?:\s+traces?\s+of)?|traces?\s+of"),
    ("contains", r"contains?"),
    ("negated", r"free\s+from|without|does\s+not\s+contain"),
    ("direct", r"ingredients?"),
]
_HEADERS = [(ctx, re.compile(r"(?:" + pattern + r")\b\s*[:\-]?\s*", re.IGNORECASE)) for ctx, pattern in _CLAUSES]
_CODE = re.compile(
    r"(?:(ins|e)\s*)?([0-9]{3,4})\s*([a-h]?)"
    r"(?:\s*(?:\((i{1,3}|iv|v|vi)\)|(i{1,3}|iv|v|vi)))?"
    r"(?: from (soy|sunflower|egg))?"
)
_MEASURE = re.compile(r"(?P<open>\()?\s*(?P<num>\d{1,3}(?:\.\d+)?)\s*(?P<unit>%|mg|ml|g)\s*(?(open)\))", re.IGNORECASE)
_LOCAL_NEG = re.compile(
    r"(?:(egg)less|(sugar|lactose|dairy|gluten|egg|milk|peanut|nuts?)[\s‐‑–—-]+free)\b", re.IGNORECASE
)
_OIL = re.compile(r"(non |partially |fully )?hydrogenated (.+)")
_SECTION = re.compile(
    r"(?:cookies?|noodles|white chocolate chips|chocolate chips|masala tastemaker|seasoning)(?:\s*\([^()]*%\))?\s*:",
    re.IGNORECASE,
)


def _segments(text: str, start: int, end: int) -> Iterator[tuple[int, int, str, bool]]:
    """Only split at balanced boundaries. Keep an unmatched tail verbatim."""
    stack = []
    bad = False
    i = start
    while i < end:
        ch = text[i]
        if ch in _PAIRS:
            stack.append(_PAIRS[ch])
        elif ch in ")]}":
            if not stack or stack.pop() != ch:
                bad = True
        elif not stack and (sep := _SEPARATOR.match(text, i, end) or _BOUNDARY.match(text, i, end)):
            yield start, i, sep.group(), bad
            start = sep.end()
            i = start
            bad = False
            continue
        i += 1
    yield start, end, "", bad or bool(stack)


def _groups(text: str, start: int, end: int):
    depth = 0
    opening = start
    for i in range(start, end):
        if text[i] in _PAIRS:
            if depth == 0:
                opening = i
            depth += 1
        elif text[i] in ")]}":
            depth -= 1
            if not depth:
                yield opening, i + 1


def _identity(name: str) -> dict:
    canonical = NAMES.get(name)
    if canonical:
        result = {
            "canonical_id": canonical.replace(" ", "_"),
            "normalized": canonical,
            "rule": "exact" if canonical == name else "alias",
        }
        if canonical in {
            "cocoa butter",
            "coconut milk",
            "soy milk",
            "almond milk",
            "sunflower lecithin",
            "rice bran oil",
            "palm oil",
            "vegetable oil",
            "edible vegetable oil",
            "refined palm oil",
            "soy lecithin",
            "sugarcane fibre",
            "sunflower oil",
        }:
            result.update(origin="plant", origin_basis="named botanical source")
        return result
    if ROLES.fullmatch(name):
        return {"normalized": name, "rule": "additive role"}
    return {"normalized": name, "rule": "ambiguous name" if name in AMBIGUOUS else "unmatched text", "unresolved": True}


class _Parser:
    def __init__(self, raw: str):
        self.raw = raw
        self.text = raw.translate(_TRANSLATE)
        self.items: list[Observation] = []

    def add(self, a, b, parent, ctx, **attrs):
        attrs.setdefault("normalized", name_key(self.text[a:b]))
        order = len(self.items)
        self.items.append(
            Observation(order=order, parent=parent, start=a, end=b, raw=self.raw[a:b], context=ctx, **attrs)
        )
        return order

    def parse(self, start, end, parent=None, context="direct", role=False, depth=0):
        ctx = context
        section = parent
        for a, b, sep, bad in _segments(self.text, start, end):
            while a < b and self.text[a].isspace():
                a += 1
            while a < b and self.text[b - 1].isspace():
                b -= 1
            if a < b:
                if bad or depth >= 12:
                    self.add(
                        a,
                        b,
                        section,
                        "unresolved",
                        rule="unbalanced brackets" if bad else "depth limit",
                        unresolved=True,
                    )
                else:
                    original = a
                    if advice := _ADVICE.match(self.text, a, b):
                        a = advice.end()
                        ctx = "unresolved"
                    for kind, pattern in _HEADERS:
                        if match := pattern.match(self.text, a, b):
                            ctx = kind
                            a = match.end()
                            section = parent
                            break
                    if ctx == "unresolved":
                        self.add(original, b, parent, ctx, rule="non-ingredient numeric context", unresolved=True)
                    elif a >= b:
                        self.add(original, b, parent, "unresolved", rule="empty declaration", unresolved=True)
                    else:
                        header = _SECTION.match(self.text, a, b)
                        if header and ctx == "direct" and parent is None:
                            section = self.item(a, header.end() - 1, None, "direct", False, depth)
                            ctx = "compound"
                            a = header.end()
                            while a < b and self.text[a].isspace():
                                a += 1
                        if a < b:
                            self.item(a, b, section, ctx, role, depth)
            if sep in (".", ";", "\n") and ctx != "unresolved":
                ctx = context
                section = parent

    def item(self, a, b, parent, ctx, role, depth):
        if depth >= 12:
            return self.add(a, b, parent, "unresolved", rule="depth limit", unresolved=True)
        text = self.text[a:b]
        name = name_key(text)
        if match := _LOCAL_NEG.match(text):
            target = normalize(match[1] or match[2])
            child = self.add(a, a + match.end(), parent, "negated", **_identity(target))
            rest = a + match.end()
            while rest < b and self.text[rest].isspace():
                rest += 1
            if rest < b:
                self.item(rest, b, parent, ctx, role, depth + 1)
            return child
        if name.startswith(("no ", "not ")):
            target = name.split(" ", 1)[1]
            if target in NAMES or target in AMBIGUOUS or _OIL.fullmatch(target):
                return self.add(a, b, parent, "negated", **_identity(target))
            return self.add(a, b, parent, "unresolved", rule="uncertain claim scope", unresolved=True)
        if name in {"vegan", "vegetarian", "non vegetarian", "jain"}:
            return self.add(a, b, parent, "dietary_claim", rule="dietary wording")
        if name.startswith("hydrogenated ") and name.endswith(" free"):
            return self.add(a, b, parent, "negated", **_identity(name.removesuffix(" free")))

        # Codes require a prefix or an enclosing additive role. Do not use the
        # scoring table's base-code fallback as proof of a specific subclass.
        if (match := _CODE.fullmatch(name)) and (match[1] or role):
            roman = match[4] or match[5]
            code = match[2] + match[3] + (f"({roman})" if roman else "")
            known = code in ADDITIVES
            attrs = {}
            if match[6]:
                attrs.update(
                    origin="animal" if match[6] == "egg" else "plant", origin_basis="declared from " + match[6]
                )
            elif ADDITIVES.get(code) == "maybe":
                attrs.update(origin="multiple_possible", origin_basis="local additive table")
            elif ADDITIVES.get(code) == "yes":
                attrs.update(origin="animal", origin_basis="local additive table")
            return self.add(
                a,
                b,
                parent,
                ctx,
                normalized=code,
                additive_id=code,
                additive_status="recognized" if known else "unresolved",
                unresolved=not known,
                rule="explicit prefix" if match[1] else "additive role code",
                **attrs,
            )
        if re.match(r"^(?:ins|e)\s*\d", name):
            return self.add(
                a, b, parent, ctx, rule="unresolved code syntax", unresolved=True, additive_status="unresolved"
            )

        groups = list(_groups(self.text, a, b))
        head = self.text[a : groups[0][0] if groups else b].strip()
        # A functional name followed by an inline code, e.g. Preservative-E 202.
        inline = re.fullmatch(r"(.+?)[\s:‐‑–—-]+((?:INS|E)\s*\d{3,4}\s*[a-h]?)", text, re.IGNORECASE)
        if inline and ROLES.fullmatch(name_key(inline[1])):
            index = self.add(a, b, parent, ctx, normalized=name_key(inline[1]), rule="additive role")
            self.item(a + inline.start(2), b, index, ctx, True, depth + 1)
            return index

        quantity = None
        children = []
        if not groups and (m := re.fullmatch(r"(.+?)\s+(\d{1,3}(?:\.\d+)?\s*%)", head)):
            head = m[1]
            groups = [(a + m.start(2), b)]
        claim = re.search(r"\s+no added sugars?$", head, re.IGNORECASE)
        key = name_key(head[: claim.start()] if claim else head)
        processing = None
        if match := _OIL.fullmatch(key.replace("unhydrogenated ", "non hydrogenated ")):
            processing = {"non ": "non_hydrogenated", "partially ": "partially_hydrogenated"}.get(
                match[1], "hydrogenated"
            )
            key = match[2]
        canonical = _identity(key)
        if not key or any(
            self.text[right:next_start].strip() for (_, right), (next_start, _) in zip(groups, groups[1:] + [(b, b)])
        ):
            return self.add(a, b, parent, "unresolved", rule="unparsed group or suffix", unresolved=True)
        for left, right in groups:
            measure = _MEASURE.fullmatch(self.text, left, right)
            if measure:
                unit = measure["unit"].lower()
                number = float(measure["num"])
                if (
                    quantity
                    or (unit == "%" and number > 100)
                    or ctx not in {"direct", "compound"}
                    or (not canonical.get("canonical_id") and key != "mixed spices")
                ):
                    return self.add(a, b, parent, "unresolved", rule="unsupported quantity or basis", unresolved=True)
                quantity = Quantity(
                    value=number,
                    unit=unit,
                    raw=self.raw[left:right],
                    basis="product" if unit == "%" and parent is None else "unknown",
                )
            elif right - left > 2:
                children.append((left + 1, right - 1))
            else:
                canonical.update(unresolved=True, rule="empty group")
        if len(children) == 1 and canonical.get("canonical_id"):
            left, right = children[0]
            if NAMES.get(name_key(self.text[left:right])) == canonical["normalized"]:
                children.clear()
                canonical["rule"] = "parenthetical synonym"
        label = "processing_claim" if processing and ctx in {"direct", "compound"} else ctx
        index = self.add(a, b, parent, label, processing=processing, quantity=quantity, **canonical)
        if claim:
            self.add(a + claim.start() + 1, a + len(head), index, "negated", **_identity("added sugar"))
        for left, right in children:
            self.parse(
                left, right, index, "compound" if ctx == "direct" else ctx, bool(ROLES.fullmatch(key)), depth + 1
            )
        return index


def interpret(text: str | None, *, evidence_reference: str | None = None) -> Interpretation:
    """Offsets are zero-based Unicode code points, end exclusive, in original_text."""
    parser = _Parser(text or "")
    parser.parse(0, len(parser.text))
    return Interpretation(original_text=text, evidence_reference=evidence_reference, observations=parser.items)
