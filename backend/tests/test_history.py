import json
import sqlite3
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import Settings
from app.history import Event, installed, project
from app.main import create_app
from app.models import Product
from app.repository import ProductRepository
from app.service import ProductService
from app.sources.off import OpenFoodFactsClient
from scripts.catalogue_snapshot import export_catalogue, restore_catalogue
from scripts.evidence_history import copy_database, public_export, upgrade

CODE = "8900000000012"
DATE = datetime(2025, 1, 1, tzinfo=UTC)


def observation(**kwargs):
    args = {
        "barcode": CODE,
        "event_type": "observation",
        "scope": "nutrition",
        "source_type": "off",
        "retrieved_at": DATE,
        "evidence_ref": "private/label",
        "payload": {"sugars_g": 0},
    }
    return Event(**(args | kwargs))


def review(event, **kwargs):
    args = {
        "barcode": CODE,
        "event_type": "review",
        "scope": event.scope,
        "source_type": "packaging",
        "target": event.event_id,
        "label_reviewed_at": DATE + timedelta(days=10),
        "verification": "verified",
        "reviewer_ref": "private@example.test",
        "evidence_ref": "C:/private/label",
    }
    return Event(**(args | kwargs))


@pytest.fixture
def repo(tmp_path):
    r = ProductRepository(str(tmp_path / "source.db"))
    r.upsert(
        Product(
            barcode=CODE,
            name="Example",
            ingredients_text="Rice",
            nutriments={"energy_kcal": 200, "sodium_mg": 30, "sugars_g": 0, "saturated_fat_g": 1},
        )
    )
    assert not installed(r._conn)
    upgrade(r._conn, {})
    yield r
    r._conn.close()


@pytest.mark.parametrize(
    "bad",
    [
        {"scope": "other"},
        {"payload": {}},
        {"payload": {"unknown": 1}},
        {"payload": {"sugars_g": float("inf")}},
        {"payload": "not a panel"},
        {"retrieved_at": "2020-01-01"},
        {"verification": "verified"},
        {"source_url": "file:///private"},
        {"schema_version": "42"},
        {"evidence_ref": " "},
        {"scope": "allergens", "payload": "milk"},
        {"event_type": "review"},
        {"label_reviewed_at": DATE},
    ],
)
def test_validation(bad):
    with pytest.raises(ValidationError):
        observation(**bad)


@pytest.mark.parametrize("bad", [{"reviewer_ref": None}, {"source_type": "manufacturer"}, {"label_reviewed_at": None}])
def test_verified_needs_packaging_review(bad):
    with pytest.raises(ValidationError):
        review(observation(), **bad)


def test_append_only_and_scoped_correction(repo):
    a = observation()
    repo.record_event(a)
    for sql in [
        "UPDATE product_evidence_events SET scope='brand'",
        "DELETE FROM product_evidence_events",
        "INSERT OR REPLACE INTO product_evidence_events SELECT * FROM product_evidence_events",
    ]:
        with pytest.raises(sqlite3.IntegrityError), repo._conn:
            repo._conn.execute(sql)
    for bad in [review(a, scope="ingredients"), review(a, target=uuid4()), observation(supersedes=uuid4())]:
        with pytest.raises(ValueError):
            repo.record_event(bad)
    repo.record_event(review(a))
    replacement = observation(supersedes=a.event_id, payload={"sugars_g": 1})
    repo.record_event(replacement)
    with pytest.raises(ValueError):
        repo.record_event(review(a))
    assert len(repo.history(CODE)) == 3
    h = project(repo.history(CODE))
    assert len(h.observations) == 1 and h.observations[0].verification == "unreviewed"


def test_verification_scope_and_conflict(repo):
    service = ProductService(repo)
    old = service.lookup(CODE)
    a = observation(initial_retrieval=True)
    for e in [
        a,
        observation(scope="ingredients", payload="Rice"),
        review(a),
        observation(source_type="manufacturer", payload={"sugars_g": 5}, retrieved_at=DATE + timedelta(days=80)),
        observation(source_type="manufacturer", scope="ingredients", payload="Wheat"),
    ]:
        repo.record_event(e)
    result = service.lookup(CODE)
    assert (result.product, result.assessment, result.score, result.rank) == (
        old.product,
        old.assessment,
        old.score,
        old.rank,
    )
    assert result.evidence.human_verification == "unknown"
    h = result.evidence.history
    assert h.conflicts == ["ingredients", "nutrition"] and h.conflicting_nutrients == ["sugars_g"]
    assert h.conflict_status == "unresolved" and h.triggers == ["conflict"]
    assert [o.verification for o in h.observations] == ["verified", "unreviewed", "unreviewed", "unreviewed"]
    assert h.latest_retrieved_at == DATE + timedelta(days=80) and h.original_retrieved_at == DATE
    assert h.label_reviewed_at == DATE + timedelta(days=10)
    assert h.next_review_at == DATE + timedelta(days=190) and h.schedule_basis == "packaging_review"
    assert h.freshness == "review_required"
    repo.rescore_stale("fixture")
    assert service.lookup(CODE).evidence.history == h


def test_review_transitions(repo):
    a = observation()
    repo.record_event(a)
    prev = None
    for state in ["pending_review", "verified", "disputed", "rejected"]:
        event = review(
            a, verification=state, supersedes=prev, label_reviewed_at=None if state == "pending_review" else DATE
        )
        repo.record_event(event)
        prev = event.event_id
        assert project(repo.history(CODE)).observations[0].verification == state
    with pytest.raises(ValueError):
        repo.record_event(review(a))
    assert project(repo.history(CODE)).triggers == ["rejected"]


def test_schedule_and_triggers():
    a = observation()
    assert project([]).conflict_status == "unknown"
    assert project([observation(retrieved_at=None)]).next_review_at is None
    assert project([a], now=DATE + timedelta(days=180, microseconds=-1)).freshness == "scheduled"
    assert project([a], now=DATE + timedelta(days=180)).freshness == "due"
    assert project([a], 30, DATE + timedelta(days=30)).freshness == "due"
    assert project([a, observation(event_type="reformulation", payload=None)]).triggers == ["reformulation"]
    assert not project([a, observation(payload={"energy_kcal": 90})]).conflicts
    bounded = project([a] + [observation(payload={"sugars_g": 1}) for _ in range(65)])
    assert bounded.conflicts == ["nutrition"] and bounded.omitted_observations == 2


def test_live_source_and_legacy_overwrite(repo):
    repo.upsert(repo.get(CODE), source_version="off-api-v2")
    repo.upsert(Product(barcode=CODE, name="New", status="provisional"), observation_source="submission")
    assert {e.source_type for e in repo.history(CODE)} == {"off", "submission"}
    assert project(repo.history(CODE)).latest_retrieved_at is None
    source = OpenFoodFactsClient(
        "https://fixture.test",
        "test",
        client=httpx.Client(
            transport=httpx.MockTransport(
                lambda request: httpx.Response(
                    200, json={"status": 1, "product": {"product_name": "New", "labels_tags": ["en:vegan"]}}
                )
            )
        ),
    )
    service = ProductService(repo, source)
    first = service.lookup("8901058000269")
    assert first == service.lookup("8901058000269")
    assert first.evidence.history.original_retrieved_at is not None
    assert {o.scope for o in first.evidence.history.observations} == {"barcode", "identity", "dietary"}


def test_privacy_snapshot_backup_and_restore(repo, tmp_path):
    a = observation(source_url="https://fixture.test/private", source_revision="private")
    repo.record_event(a)
    repo.record_event(review(a))
    repo.record_submission(CODE, submitted_by="private", notes="private")
    snap = tmp_path / "catalogue.json"
    export_catalogue(tmp_path / "source.db", snap)
    with TestClient(create_app(Settings(), ProductService(repo))) as client:
        response = client.get("/v1/products/" + CODE)
        assert response.status_code == 200
        data = response.json()
        assert data["evidence"]["schema_version"] == "1.1.0"
        assert data["assessment"]["mode"] == "shadow"
    public = public_export(repo._conn)
    assert public["products"][CODE] == data["evidence"]["history"]
    for output in [response.text, json.dumps(public), snap.read_text()]:
        assert "private" not in output and "reviewer_ref" not in output and "evidence_ref" not in output
    restore_catalogue(snap, tmp_path / "legacy.db")
    legacy = ProductRepository(str(tmp_path / "legacy.db"))
    assert legacy.history(CODE) is None
    assert ProductService(legacy).lookup(CODE).score == ProductService(repo).lookup(CODE).score
    backup = tmp_path / "backup.db"
    copy_database(tmp_path / "source.db", backup)
    recovered = ProductRepository(str(backup))
    assert recovered.history(CODE) == repo.history(CODE)
    assert recovered.submissions(CODE) == repo.submissions(CODE)
    with pytest.raises(FileExistsError):
        copy_database(tmp_path / "source.db", backup)
    recovered._conn.close()
    legacy._conn.close()


def test_transaction_and_demo(repo):
    demo = "2000000000015"
    repo.upsert(Product(barcode=demo, name="Demo", status="sample"))
    with pytest.raises(ValueError):
        repo.record_event(observation(barcode=demo))
    assert demo not in public_export(repo._conn)["products"]
    with pytest.raises(ValidationError):
        repo.upsert(Product(barcode=CODE, name="Changed"), observation_source="off", source_url="invalid")
    assert repo.get(CODE).name == "Example" and repo.history(CODE) == []


def test_symbols_claims_and_allergens_are_independent(repo):
    symbols = observation(scope="symbols", payload=["green dot"], source_type="packaging")
    repo.record_event(symbols)
    repo.record_event(review(symbols))
    repo.record_event(observation(scope="dietary", payload=["vegetarian"], source_type="manufacturer"))
    repo.record_event(observation(scope="allergens", payload=["milk"], source_type="retailer"))
    e = ProductService(repo, review_days=7).lookup(CODE).evidence
    assert {o.scope: o.verification for o in e.history.observations} == {
        "symbols": "verified",
        "dietary": "unreviewed",
        "allergens": "unreviewed",
    }
    assert e.history.next_review_at == DATE + timedelta(days=17)
    assert e.vegetarian_claim == e.allergen_evidence == "unknown"


def test_unsupported_schema_is_not_repaired_in_place():
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE product_evidence_events(future_column)")
    with pytest.raises(ValueError, match="Unsupported evidence schema"):
        upgrade(db, {})
    assert [row[1] for row in db.execute("PRAGMA table_info(product_evidence_events)")] == ["future_column"]
    db.close()
