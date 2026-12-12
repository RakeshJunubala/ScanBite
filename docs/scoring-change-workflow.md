# Scoring changes: preview, approval, synchronization and rollback

Use the existing engine, SQLite repository and catalogue snapshot tools. Do not
start an API using candidate code against a working database: startup can rescore
stale versions automatically. Keep the service stopped during the approved change.

## Review and preview

1. Begin with a clean working tree and record the code commit, method version,
   database product count and snapshot. Take a SQLite online-backup copy using
   `sqlite3.Connection.backup`; copy the catalogue snapshot alongside it. Store
   backups in ignored `outputs/` or ignored database-backup paths, never in Git.
2. Make a focused candidate engine change. Increment `METHOD_VERSION` for any
   change that can affect results or breakdowns. Do not change weights/thresholds
   without specific approval. The candidate code is not ready to serve production.
3. From `backend/`, run `python scripts/preview_phase1_ratings.py` for a readable
   stored-versus-candidate comparison. This legacy-named tool remains reusable and
   read-only. For changes that affect explanations without changing numbers, compare
   complete ScoreResult outputs under the old and candidate code as well.
4. Generate an exact transition plan:

   ```bash
   python scripts/rescore_catalogue.py --report ../docs/proposed-scoring-impact.json
   ```

   The plan contains source/target versions, product count, a hash of the exact
   input records and all numerical changes. Review product identities, grades,
   explanations and unknown/missing results. Obtain explicit approval. Generating
   a JSON plan does not constitute approval. Stop if additional changes appear.

## Apply an approved plan

5. Review the approval file and back up both database and snapshot again if either
   changed since preview. With API writers stopped, dry-run the approved manifest:

   ```bash
   python scripts/rescore_catalogue.py --approval ../docs/approved-scoring-impact.json
   python scripts/rescore_catalogue.py --approval ../docs/approved-scoring-impact.json --apply
   ```

   The script takes `BEGIN IMMEDIATE`, recomputes and compares the entire plan,
   refuses stale/unexpected input before writes, makes a second SQLite backup,
   and updates only `score` and `score_method_version`. Every record receives
   current method metadata, including unscored and demo records. Integrity and
   fresh score calculations are checked before commit; failures roll back the
   whole transaction. Reapplying an already-current catalogue performs no writes.
   This is a local maintenance tool, not a replacement for API access control.
6. Run the existing supported snapshot workflow:

   ```bash
   python scripts/catalogue_snapshot.py export
   ```

   SQLite and the Git JSON file cannot share one transaction. Keep the service
   stopped until both succeed. If export fails, retain backups and finish export
   or roll back the pair before restarting. Never publish a half-synchronized pair.

## Validate and publish

7. Compare every product row against the backup: only the approved numerical
   differences and scoring-version metadata may differ. Check submission history,
   product count, barcodes, raw product JSON and source metadata. Check integrity,
   every stored-versus-current score, snapshot validation and restoration, cache/API
   response consistency, alternatives and category rankings. Test demo isolation.
8. Run backend tests/lint and mobile tests/typechecking. Commit candidate code,
   approval evidence, snapshot and verification report in reviewable commits. Scan
   tracked content for secrets and verify no backup, local database or environment
   file is staged. Fetch remote state and check divergence. Push only when approved,
   to a review branch when main-branch changes are not approved. Never force-push.
9. Restart/deploy only under separate operational authorization, using the matching
   code and data version together. A Git push is not a deployment authorization.

## Rollback

Stop API writers. Preserve a fresh copy of the current database/snapshot first:
restoring an older backup would otherwise discard later contributions. Use a
matching previous code checkout and restore the complete paired backup:

```python
import sqlite3
from contextlib import closing
from pathlib import Path

# Run from the repository root while the API is stopped.
backup = Path("outputs/phase1b-20261212/pre-activation")
with closing(sqlite3.connect(f"file:{(backup / 'products.db').resolve().as_posix()}?mode=ro", uri=True)) as source:
    with closing(sqlite3.connect("backend/data/products.db")) as destination:
        source.backup(destination)
Path("backend/data/catalogue.json").write_bytes((backup / "catalogue.json").read_bytes())
```

For the Phase 1B transition, previous compatible code is commit `3d9f613`
(`0.2-draft`). Use a separate/detached checkout or reviewable revert commits; do
not rewrite published history or force-push. Under the previous code, validate
snapshot, SQLite integrity and all stored scores before restarting. Do not open
the restored old database under the newer API first, because startup rescoring
would undo the rollback. A snapshot-only restore omits private submission history;
use the full SQLite backup when that history must be retained.
