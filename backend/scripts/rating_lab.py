"""Local-only rehearsal. Never open the maintained repository for writes."""

import argparse
import sqlite3
from contextlib import closing
from pathlib import Path

import uvicorn

from app.config import Settings
from app.main import create_app
from app.rating import POLICY, RatingService
from app.repository import ProductRepository
from app.service import ProductService


def lab(snapshot: Path, mode=None):
    if mode not in (None, "legacy", POLICY):
        raise ValueError("Unsupported rating mode")
    path = snapshot.resolve(strict=True)
    root = Path(__file__).resolve().parents[2] / "outputs" / "phase2b4b"
    if not path.is_relative_to(root) or path.suffix != ".db":
        raise ValueError("Use a disposable snapshot under outputs/phase2b4b")
    repo = ProductRepository(":memory:")
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        db.backup(repo._conn)
    service = (RatingService if mode == POLICY else ProductService)(repo)
    return create_app(
        Settings(database_path=":memory:", off_enabled=False, seed_samples=False, admin_token=""), service
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--mode", choices=["legacy", POLICY])
    parser.add_argument("--port", type=int, default=8019)
    args = parser.parse_args()
    uvicorn.run(lab(args.snapshot, args.mode), host="127.0.0.1", port=args.port)
