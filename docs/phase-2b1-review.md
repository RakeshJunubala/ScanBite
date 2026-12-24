# ScanBite Phase 2B.1 implementation review

**Shadow mode only.** Of 735 rated real products, 532 meet the pilot requirements. The other 203 keep their existing grades, ranks and recommendation behaviour. Eligibility describes input availability. It establishes neither scientific validity, safety nor human verification.

Phase 1C remains open. The owner previously confirmed Android health connectivity. Physical-device application smoke tests remain deferred.

## Revision and scope

The clean checkout of RakeshJunubala/ScanBite on `phase1b-scoring-closure` matched reviewed commit `1f66b3c61bffa0eadbf157e5dce1f8523bbd63be`. Created `feature/phase2b1-evidence-intelligence` there. The review branch still points at that commit. Local commits `99509a8` (API, evidence and policy tests) and `6b50619` (impact, examples and regression) precede this report. No merge, push or deployment. The existing Phase 1C process on port 8000 was left alone. The new API was exercised in process.

| Files | Work |
|---|---|
| `backend/app/evidence.py` | New evidence construction and separate eligibility function |
| `backend/app/models.py` | Optional response fields, typed states and private cache metadata |
| `backend/app/plausibility.py`, `backend/app/sources/off.py` | Preserve sanitiser classifications and failed numeric conversions |
| `backend/app/repository.py` | Read existing source version and preserve rejection flags across cache reads and recategorisation |
| `backend/app/service.py`, `backend/app/main.py` | Shared construction for lookup, search, alternatives and submission |
| `backend/tests/test_evidence.py`, `backend/tests/test_evidence_catalogue.py` | New policy, API, isolation and full-catalogue tests |
| `backend/scripts/evidence_impact.py` | New read-only cross-tab generator |
| `docs/phase-2b1-impact.csv`, `docs/phase-2b1-examples.json`, `docs/phase-2b1-review.md` | New results, response captures and review |

## Response contract

The original product, score and rank remain in place. The direct score endpoint keeps its ScoreResult contract. ProductResult adds optional `evidence` (schema `1.0.0`) and `assessment` (policy `pilot-1`, mode `shadow`). Scoring stays at `0.2.1-draft`. No new numerical score or changes to weights, caps, penalties or thresholds.

* Nutrition rating records whether the current score exists. Core evidence reports energy_kcal, sugars_g, saturated_fat_g and sodium_mg individually. A zero is a reported numeric zero, with no claim about the measurement process. Missing fields are listed. Invalid and contradictory inputs retain separate states. Withheld means the existing whole-panel rejection rule removed a peer value.
* Text availability requires non-whitespace content. Exhaustiveness stays unknown. Additive evidence uses existing extraction and table data. Unknown codes and ambiguous or missing origins remain unresolved. Inferred animal additives are separate from source labels. Empty inference lists give no assurance of absence.
* A vegetarian claim requires a matching reported label. Missing declarations stay unknown. Reported allergens and precautionary traces remain separate. Null claim lists mean no usable data. No suitability decision is made.
* Provenance uses the stored status and source version where present. A version can be an import identifier. A verified status records the existing flag only. Independent packaging evidence and freshness remain unknown. No dates, review events or revisions were inferred from database update times. Private submission records stay private.
* Newly rejected measurements retain classification flags in existing product JSON. The API excludes private metadata from product input and output. No database migration or event history. Initial external lookup reads back the stored record just like subsequent requests. Legacy records with lost values cannot establish why they are missing. Older writers that reserialize only public product fields may lose the flags.

The pilot checks rejection first, then two or more gaps (both unknown), one gap (partial), and finally text availability (provisional without text, eligible with it). Only eligible has composite_eligible true. Additive uncertainty, verification and freshness do not veto eligibility.

## Catalogue results

[Full category × current verdict × state CSV](phase-2b1-impact.csv) separates demos and retains uncategorised products. All ten requested metrics matched. There were 930 records, 922 real and 8 demo. All 8 demos were eligible.

| Real products by existing verdict | Eligible | Provisional | Partial | Unknown | Total |
|---|---:|---:|---:|---:|---:|
| Great | 71 | 11 | 9 | 0 | 91 |
| Good | 48 | 5 | 5 | 0 | 58 |
| Limit | 72 | 20 | 18 | 0 | 110 |
| Avoid | 341 | 79 | 56 | 0 | 476 |
| Unknown | 0 | 0 | 0 | 187 | 187 |
| Total | 532 | 115 | 88 | 187 | 922 |

Of the 203 currently rated products that would lose final-grade eligibility, 48 are snacks, 36 biscuits, 27 uncategorised, 22 drinks and 19 soft drinks. Ingredient collection alone could address 115 records under this pilot, subject to checking the text.

## Actual API examples

[Full HTTP 200 response bodies](phase-2b1-examples.json) are grouped by shadow state and GET path. Each was replayed and compared against the saved JSON. The examples contain data from [Open Food Facts and contributors](https://world.openfoodfacts.org/) under [ODbL](https://opendatacommons.org/licenses/odbl/1-0/).

| GET /v1/products/{barcode} | Product | Existing score | Shadow result |
|---|---|---:|---|
| 0070970474088 | Chewy spicy candies | 16 | Eligible despite unknown codes 1400 and 297 |
| 0015000047757 | Yogurt blends snack | 26 | Provisional, no ingredient text |
| 0073935942400 | Manner wafers | 19 | Partial, missing sodium |
| 0020357122682 | Milk | null | Unknown, all four missing |

## Verification

* Backend virtual environment, `python -m pytest -q` passed 246 tests, including 27 new cases. One Starlette TestClient deprecation warning about httpx. No dependency changes.
* `python -m ruff check app tests scripts` passed. Mobile `npm run test:logic` passed 25 of 25 with zero skips. `npm run typecheck` passed. No standalone mobile lint script is configured.
* SQLite integrity passed on the isolated copy and the temporary catalogue restore. The report opens the snapshot read-only and runs queries against an in-memory backup. Reproduce from backend with `python scripts/evidence_impact.py ../outputs/phase2b1/isolated.db`. CSV output matched the committed report. Tests use temporary or in-memory databases and mocked external responses.
* All 930 stored numerical scores or nulls reproduced. The SHA-256 of sorted-key JSON for barcode-ordered legacy product, score and rank responses matched the pre-change baseline and independent catalogue restore, `0be87c0877ad6e785e9202ff114dfc28188501f63daceee505e899822bef4217`.
* Before and after SHA-256 matched for maintained `backend/data/products.db` (`1928F355D06C000A2B9A5640AF0EAA55AED7ACD50C894655EF69DE43CD6640DE`) and `backend/data/catalogue.json` (`81C50620B2E9C679F35659F4D6D1AFBD339A3597F30265BE1C16DEB3AD9CC02B`). The isolated database remained byte-identical to the original.

## Compatibility and follow-up

Legacy clients ignoring additional JSON fields continue displaying current grades even for provisional or partial cases. Strict decoders may require updates. New clients should tolerate absent evidence from older servers. The legacy additive animal default can be misleading for unknown codes. The new evidence explicitly tracks those unresolved origins. General ingredient origins cannot be established from text alone. No mobile changes, remote profile storage or recommendation filters were added.

Track the real-mode fictional demo fallback and dietary/allergen classification defects separately pending approval. Neither is fixed here. No live OFF service or physical device was required for the isolated tests.

For Phase 2B.2, design append-only source and review events with field-level provenance, explicit unknown dates, evidence references, privacy controls and a reversible migration. Test reimports, corrections and legacy records without inventing history. Keep future SRM calculations independently versioned from policy decisions. SIID can supply structured ingredient identities and origin evidence separately from claims. Review the 203 affected records and validate client behaviour before considering activation.
