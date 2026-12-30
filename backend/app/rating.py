"""Isolated rating contract. The regular server never constructs this service."""

from typing import Literal

from pydantic import BaseModel

from .declaration_review import ReviewResult
from .evidence import assess
from .models import CategoryRank, DataStatus, Eligibility, ProductResult, ScoreBreakdown, ScoreResult, Verdict
from .plausibility import sanitise_product
from .repository import _decode
from .scoring import score_product
from .service import MIN_CATEGORY_FOR_RANK, ProductService

VERSION = "1.0.0"
POLICY = "pilot-1"
REASONS = {
    "unknown": "Insufficient or invalid information for a rating.",
    "provisional_nutrition": "Nutrition available. Ingredient information is missing.",
    "partial_nutrition": "Partial nutrition information. Check missing core nutrients.",
}


class Presentation(BaseModel):
    version: Literal["1.0.0"] = VERSION
    policy: Literal["pilot-1"] = POLICY
    state: Eligibility
    withheld: bool


class PublicScore(ScoreResult):
    rating: Presentation


class PublicProduct(ProductResult):
    score: PublicScore


class PublicReview(ReviewResult):
    score: PublicScore


def present(score, assessment):
    state = assessment.state
    if (
        assessment.policy_version != POLICY
        or assessment.composite_eligible != (state == "eligible")
        or (state == "eligible" and score.score is None)
    ):
        state = "unknown"
    withheld = state != "eligible"
    data = score.model_dump()
    if withheld:
        highs = [n.label.lower() for n in score.nutrients if n.kind == "negative" and n.level == "high"]
        reason = REASONS[state] + (" High in " + ", ".join(highs) + "." if highs else "")
        # Keep the nullable V1 shape, without components that reconstruct a score.
        # Hydrogenated fat is also a local profile alert input. Retain facts only.
        flags = [flag.model_copy(update={"penalty": 0.0}) for flag in score.processing]
        data.update(score=None, verdict=Verdict.unknown, reason=reason, processing=flags, breakdown=ScoreBreakdown())
    return PublicScore(**data, rating=Presentation(state=state, withheld=withheld))


def public_score(product):
    clean = sanitise_product(product)
    score = score_product(clean)
    return present(score, assess(clean, score)[1])


class RatingService(ProductService):
    """Only for a private, single-connection memory snapshot."""

    def __init__(self, repo, source=None):
        if repo._path != ":memory:":
            raise ValueError("Controlled ratings require a memory snapshot")
        super().__init__(repo, source)
        self._revision = -1
        self._groups = {}

    def _peers(self, product):
        # SQLite total_changes invalidates both ranks and recommendations after
        # imports or submissions. Build once per revision under the repository lock.
        with self.repo._tx() as cur:
            revision = cur.connection.total_changes
            if revision != self._revision:
                groups = {}
                for row in cur.execute(
                    "SELECT data, source_version, score FROM products WHERE score IS NOT NULL ORDER BY score DESC, name ASC, barcode"
                ):
                    p = _decode(row)
                    s = public_score(p)
                    if p.category and s.score is not None and s.score == row["score"]:
                        groups.setdefault((p.category, p.status is DataStatus.sample), []).append((p, s.score))
                self._groups = groups
                self._revision = revision
            return self._groups.get((product.category, product.status is DataStatus.sample), [])

    def result(self, product, *, ranked=False):
        base = super().result(product)
        score = present(base.score, base.assessment)
        rank = None
        if ranked and score.score is not None and product.category:
            peers = self._peers(product)
            if len(peers) >= MIN_CATEGORY_FOR_RANK and any(
                p.barcode == product.barcode and n == score.score for p, n in peers
            ):
                below = sum(n < score.score for _, n in peers)
                rank = CategoryRank(
                    category=product.category,
                    total=len(peers),
                    better_than_percent=round(below / (len(peers) - 1) * 100),
                )
        return PublicProduct(
            product=base.product, score=score, assessment=base.assessment, evidence=base.evidence, rank=rank
        )

    def alternatives(self, barcode, limit=3):
        current = self.lookup(barcode)
        if not current or current.score.score is None or not current.product.category:
            return []
        better = [p for p, n in self._peers(current.product) if n > current.score.score and p.barcode != barcode]
        return [self.result(p) for p in better[:limit]]

    def search(self, query, limit=20):
        # Never sort withheld search results by their hidden scores.
        like = f"%{query.strip().lower()}%"
        with self.repo._tx() as cur:
            rows = cur.execute(
                """SELECT data,source_version FROM products
             WHERE (lower(name) LIKE ? OR lower(coalesce(brand,'')) LIKE ?)
             AND status!='sample' ORDER BY name,barcode LIMIT ?""",
                (like, like, limit),
            ).fetchall()
        return [self.result(_decode(row)) for row in rows]
