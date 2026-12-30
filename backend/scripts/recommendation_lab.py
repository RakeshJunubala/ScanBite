"""Explicit loopback-only recommendation rehearsal, using the isolated V1 lab."""

import argparse
from pathlib import Path
from threading import Lock

import uvicorn
from fastapi import HTTPException

from app.recommendations import VERSION, Engine
from app.service import is_valid_barcode, normalize_barcode
from app.sources.off import SourceUnavailable
from scripts.rating_lab import POLICY, lab


def attach(app, minimum=5):
    if minimum not in (1, 5, 10):
        raise ValueError("Unsupported threshold")
    lock = Lock()

    @app.get("/v1/products/{barcode}/recommendations")
    def recommendations(barcode: str, version: str = VERSION):
        if version != VERSION:
            raise HTTPException(406, "unsupported_recommendations")
        code = normalize_barcode(barcode)
        if not is_valid_barcode(code):
            raise HTTPException(400, "invalid_barcode")
        with lock:
            if not hasattr(app.state, "engine"):
                app.state.engine = Engine(app.state.service)
        try:
            source = app.state.service.lookup(code)
        except SourceUnavailable as exc:
            raise HTTPException(503, "source_unavailable") from exc
        if source is None or source.product.status.value == "sample":
            raise HTTPException(404, "not_found")
        return app.state.engine.evaluate(source, minimum)[0]

    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--minimum", type=int, choices=[1, 5, 10], default=5)
    parser.add_argument("--port", type=int, default=8025)
    args = parser.parse_args()
    uvicorn.run(attach(lab(args.snapshot, POLICY), args.minimum), host="127.0.0.1", port=args.port)
