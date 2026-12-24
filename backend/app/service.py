"""Product lookup: our database first, then Open Food Facts."""

from __future__ import annotations

from .evidence import assess
from .history import SCHEMA, project
from .models import CategoryRank, DataStatus, Product, ProductResult, ScoreResult
from .plausibility import sanitise_product
from .repository import ProductRepository
from .scoring import score_product
from .sources.off import OpenFoodFactsClient, ProductSource

# Below this many scored products, a percentile is noise wearing a number.
MIN_CATEGORY_FOR_RANK = 8


def normalize_barcode(code: str) -> str:
    """Strip spaces and turn a 12-digit UPC-A into the 13-digit form OFF stores."""
    code = "".join(code.split())
    return "0" + code if len(code) == 12 and code.isdigit() else code


def is_valid_barcode(code: str) -> bool:
    """EAN-8, UPC-A (12) or EAN-13 digits with a correct check digit."""
    if not code.isdigit() or len(code) not in (8, 12, 13):
        return False
    digits = [int(d) for d in code]
    body, check = digits[:-1], digits[-1]
    # Weights 3,1,3,... counted from the digit next to the check digit.
    total = sum(d * (3 if i % 2 == 0 else 1) for i, d in enumerate(reversed(body)))
    return (10 - total % 10) % 10 == check


class ProductService:
    def __init__(self, repo: ProductRepository, source: ProductSource | None = None, *, review_days: int = 180):
        if review_days < 1:
            raise ValueError("Review interval must be positive")
        self.review_days = review_days
        self.repo = repo
        self.source = source

    def lookup(self, barcode: str) -> ProductResult | None:
        """Our database first, then the source. None means nobody has it.

        Lets SourceUnavailable through on purpose, so the caller can say "we
        couldn't check" rather than "it doesn't exist". Anything already cached
        is answered from our own database and never depends on the source.
        """
        product = self.repo.get(barcode)
        if product is None and self.source is not None:
            product = self.source.fetch(barcode)
            if product is not None:
                if isinstance(self.source, OpenFoodFactsClient):
                    self.repo.upsert(product, observation_source="off", source_url=self.source.product_url(barcode))
                else:
                    self.repo.upsert(product)
                product = self.repo.get(barcode)  # respond with the stored, sanitised record
        if product is None:
            return None
        return self.result(product, ranked=True)

    def result(self, product: Product, *, ranked: bool = False) -> ProductResult:
        product = sanitise_product(product)
        score = score_product(product)
        evidence, assessment = assess(product, score)
        history = self.repo.history(product.barcode)
        if history is not None:
            evidence.schema_version = SCHEMA
            evidence.history = project(history, self.review_days)
            evidence.freshness = evidence.history.freshness
        return ProductResult(product=product, score=score, rank=self.rank(product, score) if ranked else None,
                             evidence=evidence, assessment=assessment)

    def rank(self, product: Product, score: ScoreResult) -> CategoryRank | None:
        """Where this product stands among its category, or None if we cannot say.

        Kept out of the scoring engine on purpose: score_product() is a pure
        function of one label, while this depends on everything else we hold.
        Mixing them would make a score irreproducible from the published method.

        Silent below MIN_CATEGORY_FOR_RANK. A percentile drawn from four products
        looks precise and means nothing, and the categories that small are mostly
        ones our mapping has not learned yet.
        """
        if score.score is None or not product.category:
            return None
        below, total = self.repo.category_standing(
            product.category, score.score, sample_only=product.status is DataStatus.sample,
        )
        if total < MIN_CATEGORY_FOR_RANK:
            return None
        peers = total - 1  # everyone but this product
        if peers <= 0:
            return None
        return CategoryRank(
            category=product.category,
            better_than_percent=round(below / peers * 100),
            total=total,
        )

    def alternatives(self, barcode: str, limit: int = 3) -> list[ProductResult]:
        current = self.lookup(barcode)
        if current is None or not current.product.category or current.score.score is None:
            return []
        better = self.repo.alternatives(
            current.product.category, current.score.score, exclude=barcode, limit=limit,
            sample_only=current.product.status is DataStatus.sample,
        )
        return [self.result(p) for p in better]

    def search(self, query: str, limit: int = 20) -> list[ProductResult]:
        return [self.result(p) for p in self.repo.search(query, limit)]
