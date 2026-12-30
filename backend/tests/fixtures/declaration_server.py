"""Loopback emulator fixtures only. All records and evidence are synthetic."""

from fastapi import FastAPI, HTTPException

from app.declaration_review import with_review
from app.history import Event, migrate
from app.models import Product
from app.repository import ProductRepository
from app.service import ProductService

repo = ProductRepository(":memory:")
repo._conn.execute("BEGIN")
migrate(repo._conn)
repo._conn.commit()
app = FastAPI()
for code, title in [
    ("00000017", "Manufacturer claim"),
    ("00000024", "Legacy response"),
    ("00000031", "Malformed review"),
]:
    p = Product(
        barcode=code,
        name="Synthetic test - " + title,
        ingredients_text="Rice, salt, natural flavours",
        labels=["vegetarian"],
        allergens=[],
        nutriments={},
    )
    repo.upsert(p)
    repo.record_event(
        Event(
            barcode=code,
            event_type="observation",
            scope="dietary",
            source_type="manufacturer",
            payload=p.labels,
            evidence_ref="synthetic",
        )
    )


@app.get("/v1/products/{code}")
def product(code: str):
    result = ProductService(repo).lookup(code)
    if result is None:
        raise HTTPException(status_code=404)
    data = with_review(result, repo.history(code)).model_dump(mode="json")
    if code == "00000024":
        del data["declaration_review"]
    if code == "00000031":
        data["declaration_review"]["ingredients"]["observations"][0]["quantity"] = {"raw": []}
    return data


@app.get("/v1/products/{code}/alternatives")
def alternatives(code: str):
    return []
