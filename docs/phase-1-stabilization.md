# Phase 1 — repository stabilization and rating correctness

Historical report: the approval boundary described below was subsequently cleared
by the user in Phase 1B. See [Phase 1B closure](phase-1b-closure.md) for activation,
the new method version, synchronized scores and final verification.

Reviewed and implemented on 12 December 2026. No remote push, production deployment,
dependency installation/upgrade, database migration or catalogue update was performed.
No rating weights, grading thresholds or additive risk tiers were changed.

## Outcome and approval boundary

Demo isolation, consistent nutrition sanitisation and mobile request/image state fixes
are implemented. The corrected hydrogenation matcher is implemented and tested but
**preview-only**, pending approval of the associated rating and method-version alignment.
The existing API continues to use the default classifier. No preview flag is exposed
as an HTTP request parameter or mobile setting.

Activating that correction immediately would make one live result differ from its
stored search/recommendation score and cause snapshot score validation to reject that
record. This specific activation/rescoring step has therefore been stopped. The
read-only preview is available for review without changing existing ratings.

## Commits

| Commit | Purpose |
|---|---|
| `7143bc7` | Preserve the nine previously uncommitted demo-isolation files |
| `3d1f8e1` | Share nutrition sanitisation across scoring, lookup and submission responses |
| `78a7985` | Prepare corrected ingredient classification and read-only impact preview |
| `5bc1b61` | Fix image-source failures and result-request races |

These commits are local only. The existing nine files were manually reviewed for
scope and inspected for credential/key patterns. No unrelated modifications or real
credentials were identified. The environment example retains an empty admin token.

## Files changed and reasons

| Files | Change |
|---|---|
| `backend/app/repository.py` | Real search, alternative and percentile queries exclude samples before limiting/counting; explicit sample-only queries isolate demos |
| `backend/app/service.py` | Choose matching demo/real peer scope; reread sanitized cached records; sanitize returned lookup/search/alternative products |
| `backend/app/config.py`, `backend/.env.example`, `backend/Dockerfile` | Disable sample seeding by default; retain explicit local-demo opt-in |
| `backend/scripts/export_demo.py` | Request the sample-only catalogue so bundled demo exports still contain eight products |
| `backend/tests/test_service.py`, `backend/tests/test_demo_isolation.py` | Cover real discovery, demo preservation, limits, source scopes and rank thresholds |
| `README.md` | Document safe seeding defaults and demo isolation |
| `backend/app/plausibility.py` | Add non-finite measurement handling and a shared product-level sanitiser using existing rules |
| `backend/app/scoring/engine.py` | Sanitize all scoring inputs; provide a default-disabled corrected-classifier preview |
| `backend/app/main.py` | Sanitize submitted product data before saving and returning it |
| `backend/tests/test_validation_consistency.py` | Cover missing/malformed/negative/non-finite/valid inputs, first-vs-cached responses and API/storage agreement |
| `backend/app/scoring/ingredients.py` | Add word-boundary and local-negation matching, held behind the preview opt-in |
| `backend/tests/test_ingredients.py` | Cover negation, Unicode hyphens, positive terms, boundaries, sibling ingredients and approval gating |
| `backend/scripts/preview_phase1_ratings.py`, `backend/tests/test_rating_preview.py` | Read-only whole-catalogue preview; verify no file modification and no creation of missing databases |
| `docs/phase-1-rating-impact.json` | Reproducible comparison for the sole affected product |
| `mobile/src/components/PackImage.tsx`, `mobile/src/components/imageState.ts` | Reset errors for changed sources; ignore late errors from earlier source generations |
| `mobile/src/screens/ResultScreen.tsx`, `mobile/src/screens/resultLoader.ts` | Clear alternatives on load/retry, isolate barcode changes, cancel obsolete request lifetimes and guard all asynchronous state updates |
| `mobile/src/components/imageState.test.ts`, `mobile/src/screens/resultLoader.test.ts` | Test image resets, A→B→A source changes, request races, retries, cancellation, errors and failed history storage |
| `mobile/package.json` | Include the new logic tests in the existing test command; no dependency changes |
| `docs/phase-1-stabilization.md` | Implementation, verification, compatibility and approval report |

## Nutrition policy and API compatibility

All scoring paths now apply the existing storage policy: impossible measurements
become unknown, never guessed corrected values. Rejection of a core nutrient makes
the whole core panel untrusted, yielding no score. Non-finite values receive the same
treatment instead of leaking into scores or JSON. This is idempotent and does not
mutate the caller's Product object.

- A valid numeric panel keeps its existing score.
- Missing values remain missing; the existing one-gap/incomplete and two-gap/no-score
  behavior is retained.
- Negative or non-finite measurements are explicitly sanitized; a product submission
  can still be accepted as provisional with unknown nutrition.
- Non-numeric strings, objects or arrays retain model-validation errors (HTTP 422).
- Numeric-string coercion remains supported; no strict schema conversion was added.
- Product submission still returns HTTP 201, scoring HTTP 200, and malformed input
  HTTP 422. Response field names, request schemas and endpoint names are unchanged.
- First external lookup now returns the saved sanitized record, matching subsequent
  cache hits. Search/alternative response objects apply the same policy.

Before enabling any corrected ingredient matching, shared validation alone changed
**zero scores among all 930 existing records**.

## Ingredient correction and rating impact

The proposed matcher distinguishes non-hydrogenated/unhydrogenated oil from explicit
hydrogenated/partially hydrogenated/fully hydrogenated fat or vanaspati. Negation of
one ingredient does not hide a different positive ingredient. Word boundaries prevent
matches inside unrelated words. It remains a label-text heuristic, not general NLP.

Read-only inspection examined all 930 stored records:

| Barcode | Product | Pack | Stored/default | Proposed | Verdict |
|---|---|---|---:|---:|---|
| `8906131685029` | Slurrp Farm Milky Choco Chip Cookies | 80 g | 45 | 49 | Limit → Limit |

The proposed score removes an incorrectly applied hydrogenated-fat processing flag.
The penalty weight itself is unchanged. No other stored record changes score or
hydrogenated-fat flag under this preview.

Reproduce from `backend/`:

```bash
python scripts/preview_phase1_ratings.py
```

There is no apply option. See `docs/phase-1-rating-impact.json` for the saved output.

## Mobile state behavior

Image failure belongs to a source generation. Changing URI resets failure before
the new image is committed, including A→B→A; old error callbacks cannot poison the
new source. The same failed source continues to show its placeholder until changed.

Results use a barcode-keyed inner component and a small request-lifetime controller.
Every load/retry clears alternatives. Only the latest request can publish product
data, errors or alternative lists. Cleanup invalidates pending requests. History
failures and alternative failures do not turn a valid product into an error screen.
These helpers are tested directly without adding a renderer or test dependency.

## Verification

| Check | Result |
|---|---|
| Demo-isolation repository/service/ranking/API tests before first commit | 44 passed |
| Final complete backend suite | **213 passed** |
| Mobile logic suite | **25 passed** |
| Backend Ruff, cache disabled | Passed |
| TypeScript, no emit/incremental output | Passed |
| Git whitespace check | Passed |
| Existing database and catalogue snapshot hashes | Byte-for-byte unchanged |
| Existing snapshot validation under default scoring | All 930 records valid |
| Repeated read-only preview | Matches saved impact report |

Backend additions comprise 21 nutrition-consistency cases, 23 classifier cases and
two preview cases, in addition to the ten preserved demo-isolation cases. Mobile
adds two image-state cases and eight request-lifetime cases to the original 15.

The backend emits one existing Starlette/httpx deprecation warning. No package
upgrade was made. There is no configured mobile lint command; TypeScript and the
existing Node-based mobile test approach were used. No native UI renderer, camera,
physical-device or signed-build test was run. No live API service was started.

## Remaining risks and approval needed

1. **Approval required:** activate the corrected classifier and coordinate the scoring
   method/version, affected stored rating and Git snapshot in one reviewed change.
   Approve the 45→49 impact first. An alternative is to retain the current default
   and leave the correction pending. Nothing in this phase performs stored rescoring.
2. **Approval required:** push the local commits. No remote push has occurred.
3. Existing sample records are retained. Isolation uses their status; mislabelled
   records need manual review. Explicit demo barcode lookups remain intentional.
4. Existing bundled mobile demo scores remain at their prior version. No demo data
   or catalogue was regenerated.
5. Existing production data has not been repaired. Future malformed records are
   handled safely; broader evidence review, vegetarian/allergy uncertainty and
   product completeness remain Phase 2 work.
6. Request cancellation ignores obsolete callbacks; it does not abort the underlying
   HTTP request. Physical-device verification remains necessary.

After the approval-gated rating alignment, plan Phase 2 around explicit confidence
and dietary uncertainty, suitable alternatives and a reviewed initial catalogue.
No Phase 2 features or UI redesign were implemented here.
