"""Product storage.

Week 1 uses SQLite from the Python standard library, so the API runs with no
database server. Week 2 swaps this class for a Postgres one with the same
methods; nothing else in the app talks to the database directly.
"""

from __future__ import annotations

import json
import logging
import sqlite3
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal
from uuid import uuid4

from . import history
from .models import DataStatus, Product
from .plausibility import apply_sanitisation, sanitise
from .scoring import METHOD_VERSION, score_product
from .sources.off import category_from_tags, normalise_category

logger = logging.getLogger(__name__)

SCHEMA = """
CREATE TABLE IF NOT EXISTS products (
    barcode    TEXT PRIMARY KEY,
    name       TEXT NOT NULL,
    brand      TEXT,
    category   TEXT,
    status     TEXT NOT NULL,
    score      INTEGER,
    -- Which method produced `score`. Search and alternatives rank on the stored
    -- column while a lookup rescores from `data`, so without this a change to
    -- the scoring rules splits the two apart silently -- the detail view says 52
    -- and the "better choices" list still ranks it as 49. See rescore_stale().
    score_method_version TEXT,
    -- Where this record came from, e.g. "off-api-v2" or an export date. Lets a
    -- reimport target only what an older pull produced. When it was written is
    -- already in updated_at, so there is no separate imported_at.
    source_version TEXT,
    data       TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_products_category_score ON products (category, score);
CREATE INDEX IF NOT EXISTS idx_products_name ON products (name);

-- Who submitted what, append-only. Kept out of the products table, and out of
-- every API response, because submitted_by can be a person's email address. The
-- week-4 review tool reads this to decide whether a provisional record is
-- trustworthy, so superseded rows are history, not clutter.
CREATE TABLE IF NOT EXISTS submissions (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    barcode         TEXT NOT NULL,
    submitted_by    TEXT,
    source          TEXT,
    notes           TEXT,
    label_photo_url TEXT,
    created_at      TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_submissions_barcode ON submissions (barcode);
"""

# A verified record is never overwritten by a lower-trust source.
_TRUST = {DataStatus.verified: 3, DataStatus.provisional: 2, DataStatus.community: 1, DataStatus.sample: 0}


def _encode(product: Product) -> str:
    if not product._core_flags:
        return product.model_dump_json()
    return json.dumps({**json.loads(product.model_dump_json()), "_core_flags": product._core_flags})


def _decode(row: sqlite3.Row) -> Product:
    data = json.loads(row["data"])
    product = Product.model_validate(data)
    product._core_flags = data.get("_core_flags", {})
    product._source_version = row["source_version"]
    return product


class ProductRepository:
    def __init__(self, path: str):
        self._path = path
        self._lock = threading.Lock()
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        # One shared connection keeps ":memory:" databases alive for tests.
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._tx() as cur:
            cur.executescript(SCHEMA)
        self._migrate()

    def _migrate(self) -> None:
        """Add columns to databases created before those columns existed.

        CREATE TABLE IF NOT EXISTS is a no-op on an existing table, so a new
        column never reaches a database that already has products in it.
        """
        with self._tx() as cur:
            columns = {r["name"] for r in cur.execute("PRAGMA table_info(products)").fetchall()}
            if "score_method_version" not in columns:
                # NULL on existing rows, which rescore_stale() treats as stale.
                cur.execute("ALTER TABLE products ADD COLUMN score_method_version TEXT")
            if "source_version" not in columns:
                cur.execute("ALTER TABLE products ADD COLUMN source_version TEXT")

    @contextmanager
    def _tx(self) -> Iterator[sqlite3.Cursor]:
        with self._lock:
            cur = self._conn.cursor()
            try:
                yield cur
                self._conn.commit()
            except Exception:
                self._conn.rollback()
                raise
            finally:
                cur.close()

    def count(self) -> int:
        with self._tx() as cur:
            return cur.execute("SELECT COUNT(*) FROM products").fetchone()[0]

    def get(self, barcode: str) -> Product | None:
        with self._tx() as cur:
            row = cur.execute("SELECT data, source_version FROM products WHERE barcode = ?", (barcode,)).fetchone()
        return _decode(row) if row else None

    def history(self, barcode: str) -> list[history.Event] | None:
        with self._tx() as cur:
            if history.installed(cur.connection):
                return history.events(cur.connection, barcode)
        return None

    def record_event(self, event: history.Event) -> None:
        with self._tx() as cur:
            cur.execute("BEGIN IMMEDIATE")
            history.append(cur.connection, event)

    def upsert(self, product: Product, source_version: str | None = None, *,
               observation_source: Literal["off", "submission"] | None = None, source_url: str | None = None) -> bool:
        """Save a product. Returns False if a more trusted record already exists.

        Impossible nutrient values are dropped on the way in. This is the one
        chokepoint every source passes through -- the seed, Open Food Facts and
        user submissions all land here -- so a value that cannot be true never
        reaches storage, whoever sent it.
        """
        existing = self.get(product.barcode)
        if existing and _TRUST[existing.status] > _TRUST[product.status]:
            return False

        clean, checked = sanitise(product.nutriments, is_drink=product.is_drink)
        if not checked.ok:
            logger.warning("Dropped implausible values for %s: %s", product.barcode, checked.summary())
            product = apply_sanitisation(product, clean, checked)

        score = score_product(product).score
        with self._tx() as cur:
            cur.execute(
                """
                INSERT INTO products
                    (barcode, name, brand, category, status, score, score_method_version,
                     source_version, data, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
                ON CONFLICT(barcode) DO UPDATE SET
                    name=excluded.name, brand=excluded.brand, category=excluded.category,
                    status=excluded.status, score=excluded.score,
                    score_method_version=excluded.score_method_version,
                    source_version=excluded.source_version, data=excluded.data,
                    updated_at=excluded.updated_at
                """,
                (
                    product.barcode,
                    product.name,
                    product.brand,
                    product.category,
                    product.status.value,
                    score,
                    METHOD_VERSION,
                    source_version,
                    _encode(product),
                ),
            )
            if history.installed(cur.connection):
                # Preserve a legacy OFF snapshot before its first explicit replacement.
                # Its import marker is neither a source revision nor a retrieval date.
                if existing and existing._source_version == "off-api-v2" and not history.events(
                    cur.connection, product.barcode
                ):
                    self._observe(cur.connection, existing, "off", None, None, "legacy:off-api-v2")
                if observation_source:
                    retrieved = datetime.now(UTC) if observation_source == "off" else None
                    self._observe(cur.connection, product, observation_source, source_url, retrieved, str(uuid4()),
                                  initial=existing is None and retrieved is not None)
        return True

    @staticmethod
    def _observe(db, product, source, url, retrieved, reference, *, initial=False):
        values = history.fields(product.model_dump())
        if source == "off" and product.name == "Unnamed product":
            values.pop("identity", None)
        for scope, value in values.items():
            history.append(db, history.Event(
                barcode=product.barcode, event_type="observation", scope=scope, payload=value,
                source_type=source, source_url=url, retrieved_at=retrieved, evidence_ref=reference,
                initial_retrieval=initial,
            ))

    def renormalise_categories(self) -> int:
        """Bring stored categories in line with the current mapping. Returns how many changed.

        Products carrying their source's tags are re-derived from those, so an
        improvement to the priority order reaches them -- a potato wafer filed
        under biscuits because Open Food Facts' hierarchy cascades can be moved
        once the ordering is fixed.

        Rows imported before we kept the tags fall back to normalising the stored
        value, which is itself a tag. That clears junk like "Groceries" and maps
        "peanut-butters", but it cannot correct a value that is already one of
        ours and simply wrong. Those need a re-import.

        The category lives in two places, the column that `alternatives` filters
        on and the JSON the app displays. Both move together or a product is
        ranked in one category and shown in another.
        """
        with self._tx() as cur:
            rows = cur.execute("SELECT barcode, category, data, source_version FROM products").fetchall()

        updates = []
        for row in rows:
            product = _decode(row)
            new = category_from_tags(product.category_tags) if product.category_tags else normalise_category(row["category"])
            if new == row["category"]:
                continue
            updates.append((new, _encode(product.model_copy(update={"category": new})), row["barcode"]))

        if updates:
            with self._tx() as cur:
                cur.executemany("UPDATE products SET category = ?, data = ? WHERE barcode = ?", updates)
        return len(updates)

    def stale_count(self, version: str = METHOD_VERSION) -> int:
        """Rows whose stored score was produced by a different method version."""
        with self._tx() as cur:
            return cur.execute(
                "SELECT COUNT(*) FROM products WHERE score_method_version IS NOT ?", (version,)
            ).fetchone()[0]

    def rescore_stale(self, version: str = METHOD_VERSION) -> int:
        """Recompute every score not produced by the current method. Returns how many.

        Run this whenever METHOD_VERSION changes. The product itself is stored as
        JSON in `data`, so rescoring needs no network and no source lookup -- it
        replays the current engine over what we already hold.

        `IS NOT` rather than `!=` so that NULL (a row written before the column
        existed) counts as stale instead of silently comparing unequal to
        everything and nothing.
        """
        with self._tx() as cur:
            rows = cur.execute(
                "SELECT barcode, data FROM products WHERE score_method_version IS NOT ?", (version,)
            ).fetchall()

        if not rows:
            return 0

        updates = []
        for row in rows:
            product = Product.model_validate_json(row["data"])
            updates.append((score_product(product).score, version, row["barcode"]))

        with self._tx() as cur:
            cur.executemany(
                "UPDATE products SET score = ?, score_method_version = ? WHERE barcode = ?", updates
            )
        return len(updates)

    def record_submission(
        self,
        barcode: str,
        submitted_by: str | None = None,
        source: str | None = None,
        notes: str | None = None,
        label_photo_url: str | None = None,
    ) -> None:
        """Log where a submitted product came from. Never returned by the API."""
        with self._tx() as cur:
            cur.execute(
                """
                INSERT INTO submissions (barcode, submitted_by, source, notes, label_photo_url)
                VALUES (?, ?, ?, ?, ?)
                """,
                (barcode, submitted_by, source, notes, label_photo_url),
            )

    def submissions(self, barcode: str) -> list[dict]:
        """Submission history for one barcode, newest first. For the review tool."""
        with self._tx() as cur:
            rows = cur.execute(
                "SELECT * FROM submissions WHERE barcode = ? ORDER BY id DESC", (barcode,)
            ).fetchall()
        return [dict(r) for r in rows]

    def category_standing(self, category: str, score: int, *, sample_only: bool = False) -> tuple[int, int]:
        """How many scored products in this category score lower, and how many there are.

        Counts strictly below, so products tied on a score do not claim to beat
        each other. The total includes the product being asked about.
        Real products and explicitly requested demo products never share peers.
        """
        with self._tx() as cur:
            row = cur.execute(
                """
                SELECT
                    (SELECT COUNT(*) FROM products
                      WHERE category = ? AND score IS NOT NULL AND score < ?
                        AND (status = 'sample') = ?) AS below,
                    (SELECT COUNT(*) FROM products
                      WHERE category = ? AND score IS NOT NULL
                        AND (status = 'sample') = ?) AS total
                """,
                (category, score, sample_only, category, sample_only),
            ).fetchone()
        return row["below"], row["total"]

    def alternatives(
        self, category: str, better_than: int, exclude: str, limit: int = 3, *, sample_only: bool = False,
    ) -> list[Product]:
        """Higher-scoring peers: real by default, demo-only when explicitly requested."""
        with self._tx() as cur:
            rows = cur.execute(
                """
                SELECT data, source_version FROM products
                WHERE category = ? AND score > ? AND barcode != ?
                  AND (status = 'sample') = ?
                ORDER BY score DESC, name ASC LIMIT ?
                """,
                (category, better_than, exclude, sample_only, limit),
            ).fetchall()
        return [_decode(r) for r in rows]

    def search(self, query: str, limit: int = 20, *, sample_only: bool = False) -> list[Product]:
        """Search one catalogue only; sample_only is for the offline demo exporter."""
        like = f"%{query.strip().lower()}%"
        with self._tx() as cur:
            rows = cur.execute(
                """
                SELECT data, source_version FROM products
                WHERE (lower(name) LIKE ? OR lower(coalesce(brand, '')) LIKE ?)
                  AND (status = 'sample') = ?
                ORDER BY score DESC LIMIT ?
                """,
                (like, like, sample_only, limit),
            ).fetchall()
        return [_decode(r) for r in rows]
