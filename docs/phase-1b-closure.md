# Phase 1B — scoring activation and closure

Completed locally on 12 December 2026. The user approved the negation-aware rule
and the single 45→49 rating change. Phase 2 and deployment remain outside scope.

## State preserved

The starting working tree was clean. The five local commits were reviewed:
`7143bc7`, `3d1f8e1`, `78a7985`, `5bc1b61`, `3d9f613`. The current remote was
confirmed as the intended ScanBite GitHub repository. Fetch showed remote main
was an ancestor, five commits behind the local Phase 1 work. A separate review
branch, `phase1b-scoring-closure`, was created; remote main will not be modified.

Paired recoverable backups are local and ignored:

- `outputs/phase1b-20261212/pre-activation/products.db` — SQLite backup, integrity OK.
- `outputs/phase1b-20261212/pre-activation/catalogue.json` — exact previous snapshot.
- The guarded apply script also made `backend/data/products.backup-20261212-081438-352540.db`.

## Changes

- Scoring version: **0.2-draft → 0.2.1-draft**.
- The negation-aware matcher is now the actual default. Removed preview-only
  classifier switches from the engine and parser; retained a read-only comparison
  tool that compares stored scores against the active candidate engine.
- No weights, thresholds or additive-risk classifications changed.
- Added `scripts/rescore_catalogue.py`: exact approved-plan comparison, backup,
  transactional updates, validation, rollback on error and idempotent repeat.
- Used the existing snapshot export command; no migrations or new framework.
- Added six rescore regression cases covering dry-run, backup, idempotence,
  unapproved/stale plans and transactional rollback.

## Actual impact

All 930 records received scoring-version metadata `0.2.1-draft`. Exactly one
numeric rating changed:

| Product | Barcode | Before | After | Grade |
|---|---|---:|---:|---|
| Slurrp Farm Milky Choco Chip Cookies, 80 g | 8906131685029 | 45 | 49 | Limit → Limit |

The corrected hydrogenated-fat processing flag changes for this product as
approved. No stored product identity, raw ingredient/nutrition data, labels,
allergen classification, source metadata or product timestamp changed. No record
was added/deleted. Submission history is unchanged. Totals remain 930 records,
743 scored and 187 unscored, including eight isolated fictional samples.

`phase-1b-approved-impact.json` is the exact pre-update plan, not a second data
source. `phase-1b-verification.json` records the successful post-update checks.
The older Phase 1 impact report remains historical evidence of the preview.

## Verification

- **219 backend tests passed**; backend Ruff lint passed.
- **25 mobile tests passed**; TypeScript no-emit checks passed.
- SQLite integrity OK; all 930 records matched current scoring and method metadata.
- Read-only injected repository/API checks exercised GET lookup for every barcode,
  cached service lookup, recommendations and category-rank population consistency.
- Compared all database columns to backup; only score/version fields changed.
- Snapshot validated, matched every product and metadata field, and restored to
  a temporary database successfully.
- Demo products remain isolated in search, recommendations and rankings.
- Reapplying the approved plan is a no-op.

One existing Starlette/httpx deprecation warning remains. Mobile has no separate
lint command; TypeScript and its existing logic suite were run. Native rendering,
camera permissions/scanning, storage and signed builds still require physical
Android/iOS testing. The bundled mobile demo remains at its earlier draft version;
it was intentionally not regenerated. Scoring remains a draft method.

## Recovery and follow-up

Follow `scoring-change-workflow.md` for repeatable changes and rollback. Restore
the paired backup with matching previous code `3d9f613`, while API writers are
stopped. Preserve later contributions before restoring an older backup.

Phase 1 functionality is complete. Push is authorized only after checks/security
review pass, on the review branch. Merging into main and deployment require
separate approval. No Phase 2 implementation was started.
