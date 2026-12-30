"""Additional exact evidence in the opt-in assessment only. Preserve damaged rows."""

import re

from .ingredient_interpretation import Observation

PREVIEW = "declarations-0.1.2"

# Capture only the source words. Do not repair OCR, infer from additive codes
# or carry a direct ingredient interpretation into a precautionary list.
_RULES = (
    ("direct", "wheat", r"^\s*(refined wheat flour)(?= maida\),| ned palm oil | edible vegetable oil \()"),
    ("direct", "peanut", r"\bpeanut butter ingredients:\s*(roasted peanuts) \(\d+%\),"),
    ("direct", "almond", r"\bhoney \d+% (almonds) \d+%,"),
    ("contains", "soy", r"\ballergen declaration:\s*contains oats,\s*(soy)&milk\."),
    ("contains", "soy", r"\ballergen info:\s*contains peanuts and (soya) peanut butter \("),
    ("direct", "soy", r"\bemulsifier \((soy lecithin) e322\(i\)\),"),
    ("direct", "soy", r",\s*hydrolyzed vegetable protein (soya)\),"),
    ("direct", "soy", r",\s*(soya powder|soy crisps),"),
    ("direct", "soy", r",\s*protein blend \d+% \(\s*(soy) \+ wpc\),"),
    ("direct", "soy", r",\s*emulsifier \[lecithin \(from (soyabean)\)\],"),
    ("cross_contact", "peanut", r"\bpacked in a factory that handles (peanuts),"),
    ("cross_contact", "wheat", r"\bin a plant that also processes (wheat),"),
    ("may_contain", "soy", r"\bmay contain tree nuts,\s*(soy) \*refers to"),
    ("may_contain", "soy", r"\bmay contain traces of wheat, milk, (soy) mustard,"),
    ("may_contain", "soy", r"\bmay contain: wheat, nut:, sesame seeds (soy),"),
    ("may_contain", "sesame", r"\bmay contain: wheat, nut:, (sesame seeds) soy,"),
    ("may_contain", "soy", r"\bmay contain tree nuts, gluten, sesame seed, milk, (soya) & mustard seed\b"),
)
_GUARD = re.compile(
    r"\b(?:no|not|free|without|avoid|may|might|traces?|facility|factory|equipment|handles?|"
    r"processed|packed|manufactured|contains?|less|reduced|low|zero|possible|optional)\b",
    re.IGNORECASE,
)


def recover(text, offset):
    matches = []
    for context, identity, pattern in _RULES:
        for match in re.finditer(pattern, text, re.IGNORECASE):
            prefix = re.sub(
                r"\bno\.(?=\s*[-\d])|contains one or more of the followings:",
                "",
                text[: match.start()],
                flags=re.IGNORECASE,
            )
            if _GUARD.search(prefix) and context in {"direct", "contains"}:
                continue
            if context in {"may_contain", "cross_contact"} and re.search(
                r"\b(?:no|not|never|without)\b[^.;\n]*$", text[: match.start()], re.IGNORECASE
            ):
                continue
            matches.append((*match.span(1), context, identity))
    for order, (start, end, context, identity) in enumerate(sorted(matches), offset):
        yield Observation(
            order=order,
            parent=None,
            start=start,
            end=end,
            raw=text[start:end],
            normalized=identity,
            canonical_id=identity,
            context=context,
            rule="explicit wording in a damaged declaration",
        )
