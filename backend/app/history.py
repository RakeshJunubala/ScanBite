"""Private immutable observations. Only project() builds public history."""

import json
import sqlite3
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID, uuid4

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, FiniteFloat, model_validator

Scope = Literal[
    "identity",
    "barcode",
    "brand",
    "category",
    "nutrition",
    "ingredients",
    "allergens",
    "traces",
    "dietary",
    "symbols",
    "images",
]
Source = Literal["off", "manufacturer", "retailer", "packaging", "submission", "other"]
Status = Literal["unreviewed", "pending_review", "verified", "disputed", "rejected"]
Freshness = Literal["unknown", "scheduled", "due", "review_required"]
SCHEMA = "1.1.0"


def fields(data: dict) -> dict:
    """Observations describe mapped values, never an invented declaration of absence."""
    result = {}
    for name, scope in {
        "barcode": "barcode",
        "name": "identity",
        "brand": "brand",
        "category": "category",
        "nutriments": "nutrition",
        "ingredients_text": "ingredients",
        "allergens": "allergens",
        "traces": "traces",
        "labels": "dietary",
        "image_url": "images",
    }.items():
        value = data.get(name)
        if isinstance(value, dict):
            value = {k: v for k, v in value.items() if v is not None}
        elif isinstance(value, str):
            value = value.strip()
        elif isinstance(value, list):
            value = [v.strip() for v in value if v.strip()]
        if value:
            result[scope] = value
    return result


class Event(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, frozen=True)
    event_id: UUID = Field(default_factory=uuid4)
    barcode: str = Field(pattern=r"^[0-9]{8,14}$")
    event_type: Literal["observation", "review", "reformulation"]
    scope: Scope
    source_type: Source
    source_url: str | None = Field(None, pattern=r"^https?://[^\s]+$")
    source_revision: str | None = Field(None, min_length=1)
    retrieved_at: AwareDatetime | None = None
    initial_retrieval: bool = False
    label_reviewed_at: AwareDatetime | None = None
    reviewer_ref: str | None = Field(None, min_length=1)
    verification: Status = "unreviewed"
    evidence_ref: str = Field(min_length=1)
    payload: str | list[str] | dict[str, FiniteFloat] | None = None
    target: UUID | None = None
    supersedes: UUID | None = None
    schema_version: Literal["1.1.0"] = SCHEMA

    @model_validator(mode="after")
    def validate_event(self):
        review = self.event_type == "review"
        if self.initial_retrieval and (not self.retrieved_at or self.event_type != "observation"):
            raise ValueError("An original retrieval requires a dated observation")
        if review != (self.target is not None) or review != (self.verification != "unreviewed"):
            raise ValueError("A review must target an observation and state a decision")
        if review and self.verification != "pending_review" and not self.reviewer_ref:
            raise ValueError("Decision requires a private reviewer reference")
        if self.label_reviewed_at and not (
            review and self.source_type == "packaging" and self.reviewer_ref and self.verification != "pending_review"
        ):
            raise ValueError("Packaging review date requires an actual packaging review")
        if self.verification == "verified" and self.label_reviewed_at is None:
            raise ValueError("Verification requires dated packaging evidence")
        if self.event_type != "observation":
            if self.payload is not None:
                raise ValueError("Only observations hold values")
        elif not self.payload:
            raise ValueError("Empty observation")
        elif self.scope == "nutrition":
            from .models import Nutriments

            if not isinstance(self.payload, dict) or not self.payload.keys() <= Nutriments.model_fields.keys():
                raise ValueError("Expected a named per-100 nutrition panel")
        elif self.scope in {"allergens", "traces", "dietary", "symbols"}:
            if not isinstance(self.payload, list) or not all(self.payload):
                raise ValueError("Expected populated declaration list")
        elif not isinstance(self.payload, str):
            raise ValueError("Expected text")
        return self


def installed(db):
    return (
        db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='product_evidence_events'").fetchone()
        is not None
    )


def migrate(db: sqlite3.Connection):
    """Caller owns an explicit transaction, including any backfill."""
    if not db.in_transaction:
        raise ValueError("Begin a transaction before migrating")
    db.execute("""CREATE TABLE IF NOT EXISTS product_evidence_events(
        event_id TEXT PRIMARY KEY NOT NULL, barcode TEXT NOT NULL REFERENCES products(barcode),
        event_type TEXT NOT NULL, scope TEXT NOT NULL, source_type TEXT NOT NULL,
        source_url TEXT, source_revision TEXT, retrieved_at TEXT, initial_retrieval INTEGER NOT NULL,
        label_reviewed_at TEXT,
        reviewer_ref TEXT, verification TEXT NOT NULL, evidence_ref TEXT NOT NULL,
        payload TEXT NOT NULL CHECK(json_valid(payload)), target TEXT REFERENCES product_evidence_events(event_id),
        supersedes TEXT UNIQUE REFERENCES product_evidence_events(event_id),
        schema_version TEXT NOT NULL CHECK(schema_version='1.1.0'),
        recorded_at TEXT NOT NULL DEFAULT(strftime('%Y-%m-%dT%H:%M:%fZ','now')))""")
    columns = {row[1] for row in db.execute("PRAGMA table_info(product_evidence_events)")}
    if columns != set(Event.model_fields) | {"recorded_at"}:
        raise ValueError("Unsupported evidence schema")
    db.execute("CREATE INDEX IF NOT EXISTS evidence_scope ON product_evidence_events(barcode,scope)")
    db.execute("CREATE INDEX IF NOT EXISTS evidence_target ON product_evidence_events(target)")
    for action in ("UPDATE", "DELETE", "INSERT"):
        guard = (
            """WHEN EXISTS(SELECT 1 FROM product_evidence_events
                   WHERE event_id=NEW.event_id OR supersedes=NEW.supersedes)"""
            if action == "INSERT"
            else ""
        )
        db.execute(f"""CREATE TRIGGER IF NOT EXISTS immutable_evidence_{action}
            BEFORE {action} ON product_evidence_events {guard}
            BEGIN SELECT RAISE(ABORT,'append-only evidence'); END""")


def events(db, barcode: str) -> list[Event]:
    if not installed(db):
        return []
    rows = db.execute("SELECT * FROM product_evidence_events WHERE barcode=? ORDER BY rowid", (barcode,))
    result = []
    for row in rows:
        data = dict(zip((col[0] for col in rows.description), row, strict=True))
        data.pop("recorded_at")
        data["payload"] = json.loads(data["payload"])
        result.append(Event.model_validate(data))
    return result


def append(db, event: Event):
    """Atomic under the caller's write transaction. No product writes."""
    if not db.in_transaction:
        raise ValueError("Begin a transaction before appending")
    event = Event.model_validate(event.model_dump())
    if not db.execute("SELECT 1 FROM products WHERE barcode=? AND status!='sample'", (event.barcode,)).fetchone():
        raise ValueError("Expected an existing real product")
    if event.target or event.supersedes:
        history = events(db, event.barcode)
        retired = {e.supersedes for e in history}
        active = {e.event_id: e for e in history if e.event_id not in retired and e.scope == event.scope}
        if event.supersedes:
            prev = active.get(event.supersedes)
            if not prev or prev.event_type != event.event_type or prev.target != event.target:
                raise ValueError("Invalid supersession")
        if event.target:
            target = active.get(event.target)
            if not target or target.event_type != "observation":
                raise ValueError("Review must match an active observation and scope")
            if any(e.target == event.target and e.event_id != event.supersedes for e in active.values()):
                raise ValueError("Explicitly supersede the prior review")
    data = event.model_dump(mode="json")
    data["payload"] = json.dumps(data["payload"], allow_nan=False, sort_keys=True)
    db.execute(
        f"INSERT INTO product_evidence_events ({','.join(data)}) VALUES ({','.join(':' + k for k in data)})", data
    )


class PublicObservation(BaseModel):
    scope: Scope
    source: Source
    retrieved_at: AwareDatetime | None
    verification: Status
    label_reviewed_at: AwareDatetime | None


class History(BaseModel):
    observations: list[PublicObservation] = Field(default_factory=list)
    omitted_observations: int = 0
    conflict_status: Literal["unknown", "unresolved", "none_detected"] = "unknown"
    conflicts: list[Scope] = Field(default_factory=list)
    conflicting_nutrients: list[str] = Field(default_factory=list)
    original_retrieved_at: AwareDatetime | None = None
    latest_retrieved_at: AwareDatetime | None = None
    label_reviewed_at: AwareDatetime | None = None
    next_review_at: AwareDatetime | None = None
    schedule_basis: Literal["unknown", "packaging_review", "source_retrieval"] = "unknown"
    freshness: Freshness = "unknown"
    triggers: list[Literal["conflict", "reformulation", "disputed", "rejected"]] = Field(default_factory=list)


def project(history: list[Event], days: int = 180, now: datetime | None = None) -> History:
    if days < 1:
        raise ValueError("Review interval must be positive")
    now = now or datetime.now(UTC)
    retired = {e.supersedes for e in history}
    active = [e for e in history if e.event_id not in retired]
    reviews = {e.target: e for e in active if e.target}
    dates = [e.retrieved_at for e in active if e.event_type == "observation" and e.retrieved_at]
    original = min((e.retrieved_at for e in active if e.initial_retrieval), default=None)
    h = History(original_retrieved_at=original, latest_retrieved_at=max(dates, default=None))
    values = {}
    for e in active:
        if e.event_type != "observation":
            continue
        review = reviews.get(e.event_id)
        h.observations.append(
            PublicObservation(
                scope=e.scope,
                source=e.source_type,
                retrieved_at=e.retrieved_at,
                verification=review.verification if review else "unreviewed",
                label_reviewed_at=review.label_reviewed_at if review else None,
            )
        )
        # Compare overlapping nutrient fields without constructing a merged panel.
        fields = e.payload if isinstance(e.payload, dict) else {"value": e.payload}
        for key, value in fields.items():
            if isinstance(value, list):
                value = tuple(sorted(value))
            values.setdefault((e.scope, key), set()).add(value)
    h.conflicts = sorted({scope for (scope, _), v in values.items() if len(v) > 1})
    h.conflicting_nutrients = sorted(k for (scope, k), v in values.items() if scope == "nutrition" and len(v) > 1)
    if h.observations:
        h.conflict_status = "unresolved" if h.conflicts else "none_detected"
    if h.conflicts:
        h.triggers.append("conflict")
    if any(e.event_type == "reformulation" for e in active):
        h.triggers.append("reformulation")
    for status in ("disputed", "rejected"):
        if any(o.verification == status for o in h.observations):
            h.triggers.append(status)
    h.label_reviewed_at = max((o.label_reviewed_at for o in h.observations if o.label_reviewed_at), default=None)
    basis = h.label_reviewed_at or h.latest_retrieved_at
    if basis:
        h.schedule_basis = "packaging_review" if h.label_reviewed_at else "source_retrieval"
        h.next_review_at = basis + timedelta(days=days)
        h.freshness = "due" if now >= h.next_review_at else "scheduled"
    if h.triggers:
        h.freshness = "review_required"
    # Bound the API, never the comparisons or the stored history.
    h.omitted_observations = max(0, len(h.observations) - 64)
    h.observations = h.observations[-64:]
    return h
