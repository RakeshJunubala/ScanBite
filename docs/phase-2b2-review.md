# ScanBite Phase 2B.2 implementation review

**Local review only.** Migration on an isolated copy preserved every product and submission. The maintained database has no new evidence table. Phase 1C device application testing remains deferred. No merge, deployment, mobile change, dependency upgrade or Phase 2B.2 push took place.

## Phase 2B.1 closure

Reviewed the clean 13-file diff and linear ancestry from `1f66b3c` through `99509a8`, `6b50619` and `1f02e2f`. The tracked JSON and CSV are the requested public examples and aggregate impact report. The dummy test token and example.test email are fixtures. No credentials, private submission history, databases, logs or unrelated files were identified. Ruff and all 246 backend tests passed again. The Phase 1 review branch remains at `1f66b3c` and local main at `3d9f613`.

Pushed only `feature/phase2b1-evidence-intelligence`. The remote head matched `1f02e2f01b35c5a6809e40a894afa78b1563e814`. [GitHub Actions run 51608323852](https://github.com/RakeshJunubala/ScanBite/actions/runs/51608323852) completed successfully for that SHA, including backend lint and tests plus mobile typecheck and logic tests. Created `feature/phase2b2-product-evidence` from this commit after CI passed.

## Implementation inventory

| Local change | Files |
|---|---|
| `519865e` event validation, projection, schema and migration tooling | New `backend/app/history.py`, `backend/scripts/evidence_history.py` |
| `e092980` configuration, response models and runtime integration | Modified `backend/app/config.py`, `backend/app/main.py`, `backend/app/models.py`, `backend/app/repository.py`, `backend/app/service.py`, `backend/app/sources/off.py` |
| `e092980` verification | New `backend/tests/test_history.py`, `backend/tests/test_history_catalogue.py` |
| Review package | New `docs/phase-2b2-review.md`, [phase-2b2-backfill.json](phase-2b2-backfill.json), [phase-2b2-examples.json](phase-2b2-examples.json) |

## Event storage and projection

Migration is explicit. The existing product, score, submission and catalogue formats are untouched. The new SQLite table `product_evidence_events` stores one event per field group.

| Columns | Meaning |
|---|---|
| event_id, barcode, event_type, scope | UUID primary key, product reference, observation/review/reformulation and a single scope |
| source_type, source_url, source_revision | Origin and optional private source details. Import batch identifiers do not stand in for revisions. |
| retrieved_at, initial_retrieval, label_reviewed_at | Timezone-aware dates and an explicit initial acquisition flag |
| reviewer_ref, verification, evidence_ref | Private reviewer reference, status, required supporting reference |
| payload, target, supersedes | Typed JSON value, reviewed observation and optional unique predecessor |
| recorded_at, schema_version | Database UTC insert time and event schema 1.1.0 |

Indexes cover barcode with scope, review targets and unique supersession. Triggers reject updates, deletes and replacement of existing event IDs. Application validation checks matching barcode, active target, scope and event kind. Use the internal `ProductRepository.record_event` method to append an Event. No new public write endpoint exists. Explicit corrections supersede an active event. Review changes must supersede the preceding review of that observation. Replacing an observation never transfers its verification.

Scopes cover identity, barcode, brand, category, mapped nutrition per 100 g/ml, ingredient declaration, allergens, traces, dietary claims, symbols and images. Nutrition retains a separate panel per observation. Lists hold declared terms. Unknown values and empty declarations do not create negative evidence. OFF cache misses and explicit submissions on migrated databases add mapped observations in the product write transaction. A legacy off-api-v2 snapshot with no history is captured before replacement without assigning a date. Other imports must explicitly record provenance. The existing submission audit insert is still a separate transaction.

Unmigrated databases retain evidence 1.0.0 with optional null history. Migrated responses use 1.1.0. The projection removes superseded entries, links reviews to active observations and exposes source types, scope, documented dates and verification states. The public list contains at most the last 64 active observations in insertion order with an omitted count. Conflict detection uses all active observations. The full stream stays private. Missing history yields unknown conflict and freshness states. Legacy product verification flags are separate from these scoped reviews.

Review states are unreviewed, pending_review, verified, disputed and rejected. Verification requires a dated packaging review with reviewer and evidence references. It applies to that observation alone. No automatic manufacturer priority, product promotion, source selection or merging occurs. A source claim can disagree with the maintained product. The projection reports evidence about the observation and does not certify the displayed product.

### Conflict and schedule example

The synthetic test `test_verification_scope_and_conflict` presents an OFF observation of 0 g sugars and Rice against a manufacturer observation of 5 g sugars and Wheat. Only the first nutrition observation receives packaging verification. The projection reports unresolved ingredients and nutrition, identifies sugars_g, triggers review and retains both sources. The later retrieval leaves the packaging date unchanged. The stored product, score, rank and assessment remain identical. No such conflict or verification was inserted into catalogue data.

Comparison uses exact overlapping nutrient values, text equality and order-independent lists. Disjoint panels stay separate. Conflicts, disputes, rejections and reformulation reports trigger review. A packaging review anchors the schedule when available. Otherwise the latest documented retrieval anchors it. The default `EVIDENCE_REVIEW_DAYS=180` is configurable. The due boundary is inclusive. This is a work schedule with no scientific expiry or rating penalty. Missing dates stay null. Recalculation never updates these dates.

## Backfill and actual API evidence

The preflight matched all 127 submission records to four existing manifests by batch and barcode and compared their evidence objects. Only fields documented by the manifest entry are recorded. UUIDs derive from batch, barcode and scope. Repeating the migration added zero events. Changed content under the same key requires correction. The recording timestamp describes insertion only. Neither product updated_at nor submission creation time supplies a source or packaging date.

| Source | Real products | Observations | Initial retrieval documented |
|---|---:|---:|---:|
| Open Food Facts refresh | 99 | 446 | 0 |
| Manufacturer | 14 | 123 | 14 |
| Retailer | 14 | 97 | 14 |
| Total | 127 | 666 | 28 |

The 99 refreshes have source revisions and documented retrieval dates, with earlier acquisition unknown. The 28 store additions have documented initial retrievals. No independent verification or packaging review was inferred. Of 922 real products, 127 were scheduled and 795 had unknown freshness. Eight demos received no events. The [read-only impact report](phase-2b2-backfill.json) includes counts by field. Historical counts in the report include superseded events if later used on a changed database.

[Actual API extracts](phase-2b2-examples.json) contain the evidence and assessment fields from four HTTP 200 GET requests through FastAPI on an in-memory copy of the migrated database. The histories matched the public export. Barcode 8901058000269 shows OFF refresh evidence, 8906131680598 manufacturer evidence, 8901042971773 retailer evidence and 0070970474088 unknown history. Contains data from [Open Food Facts and contributors](https://world.openfoodfacts.org/) under [ODbL](https://opendatacommons.org/licenses/odbl/1-0/).

## Migration, backup and rollback

Only isolated copies are authorised. The verified local copy is `outputs/phase2b2/verified.db`. Keep all database copies private. From backend, use the existing virtual environment and new destination names for each run.

```powershell
$py = '.venv/Scripts/python.exe'
$d = '../outputs/phase2b2'
& $py scripts/evidence_history.py backup "$d/baseline.db" --out "$d/preflight.db"
& $py scripts/evidence_history.py migrate-copy "$d/preflight.db" --out "$d/candidate.db"
& $py scripts/evidence_history.py report "$d/candidate.db"
& $py scripts/evidence_history.py export "$d/candidate.db" --out "$d/public-evidence.json"
```

The backup operation opens the source read-only and uses SQLite backup. Migration and backfill share a BEGIN IMMEDIATE transaction on a temporary copy. Validation, integrity or foreign-key failures roll back. The tool publishes via a same-directory hard link after validation and refuses existing destinations. Use a filesystem supporting hard links. Report and export read a consistent snapshot. Before any approved cutover, pause writes, take a fresh private backup, compare products and submissions, verify checks and preserve the old file.

For rollback, stop the test writer, make a separate backup of the candidate including private events, point DATABASE_PATH back to the previous intact copy and restart with seeding and external lookup disabled. Recheck integrity and counts. A restore from the earlier copy omits later writes. Reconcile those separately before resuming writes. Never drop the history table as a rollback shortcut.

The public evidence JSON is an independent read-only format v1 sidecar keyed by real barcode. It excludes raw payloads, files, URLs, private identifiers, reviewer details and notes. Existing catalogue v1 restore still validates supported versions and stored scores. The sidecar cannot restore private history or establish verification on import. Preserve private SQLite backups separately with restricted access. Append-only triggers are application safeguards, not tamper protection against a database administrator. No new access-control or encryption service was added.

## Verification

* Full backend suite passed 272 tests on each of two runs. One used restored catalogue data and fixture submission rows, the other used `SCANBITE_TEST_ISOLATED_COPY` pointing at the private baseline copy. One existing Starlette/httpx deprecation warning remains.
* Ruff passed on app, tests and scripts. All 25 mobile logic tests passed with zero skips. TypeScript passed. No mobile lint script is configured.
* SQLite integrity returned ok, foreign key checks returned no rows and the query plan used the barcode/scope index. Tests cover rollback after a missing manifest, incompatible schema rejection, immutable events, scoped corrections, private backup recovery, privacy, schedule boundaries, conflicts and demo isolation.
* The 930 product rows and 127 submission rows matched column for column before and after migration. The all-product legacy digest remained stable. Every category, verdict and shadow eligibility count matched the [Phase 2B.1 CSV](phase-2b1-impact.csv). Of 922 real products, 735 were rated, 532 eligible, 115 provisional, 88 partial and 187 unknown. All eight demos were eligible. The same 203 rated real products fall outside pilot eligibility. Policy pilot-1 remains shadow-only and method 0.2.1-draft is unchanged.
* Public export covered 922 real products and passed the private-field scan. The CLI impact output matched the checked-in JSON.
* Maintained database SHA-256 remained `1928F355D06C000A2B9A5640AF0EAA55AED7ACD50C894655EF69DE43CD6640DE`. Catalogue SHA-256 remained `81C50620B2E9C679F35659F4D6D1AFBD339A3597F30265BE1C16DEB3AD9CC02B`.

## Limits and Phase 2B.3 recommendations

The pilot retains mapped observations, not original media or complete source documents. Exact comparisons can flag wording and precision changes and cannot establish formulation equivalence. Review references are required but the application cannot authenticate the reviewer or verify the underlying document. Public history is intentionally limited. Projection still reads all events for each barcode. No live external, device or deployment test was performed.

Before production migration, approve reviewer permissions, evidence retention, formulation identifiers, conflict adjudication, reformulation closure and scheduling policy. Define an audited review workflow and benchmark reads before expanding coverage. Future SRM can consume versioned panels and SIID can attach controlled ingredient identities without treating source claims as verified. Neither was implemented. Migration of maintained data, eligibility activation, Phase 2B.2 push and any deployment require separate decisions.
