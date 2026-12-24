# ScanBite Phase 2B.3 mobile evidence review

**Ready for local review.** The mobile app now presents completeness, provenance and uncertainty while retaining every score and verdict. The pilot remains in shadow mode. Phase 1C physical-device testing remains open and deferred.

## Branch and recovery

Phase 2B.2 was pushed at `ac15fe685376f1c94e67ba69c5c55e8870d04238`. [GitHub Actions run 51614298072](https://github.com/RakeshJunubala/ScanBite/actions/runs/51614298072) completed successfully for that SHA, including backend and mobile-logic. The closure review covered the 13-file diff from `1f02e2f`, transaction boundaries, rollback, private fields, committed examples and the real-only public export. Starting the ordinary backend on an isolated legacy copy returned 930 products without installing the evidence table.

Resumed `feature/phase2b3-mobile-evidence` at the approved SHA with seven modified files, three new source/test files and nothing staged. Preserved the original implementation, added the remaining checks and refined the presentation. The local implementation commits are `be339fe` and `6b11144`, followed by this review package. No Phase 2B.3 push, merge or deployment. No backend, ranking, recommendation, navigation, account, profile-storage or dependency change.

## What changed

| Files | Purpose |
|---|---|
| `mobile/src/api/client.ts`, `client.api.test.ts` in the same directory | Removed offline demo fallbacks. Reject sample results and filter sample alternatives/search in real mode. Test API, missing, network, source and server errors. |
| `mobile/src/screens/HomeScreen.tsx` | Filter existing scan history by bundled demo barcodes when switching modes. No new cache. |
| `mobile/src/api/types.ts` | Optional typed evidence, scoped observations, dates and shadow assessment. |
| `mobile/src/api/evidence.ts`, `evidence.test.ts` | New presentation functions and tests for absent, malformed, unsupported and supported evidence, dates, completeness, verification, conflict and score explanations. |
| `mobile/src/screens/ResultScreen.tsx` | Compact information card, accessible expansion, consumer wording, source claim badges, qualified score copy and development-only assessment. |
| `mobile/src/profile/alerts.ts`, `alerts.test.ts` | Separate declarations, precautionary traces and unknowns. Prevent unrelated allergens and source claims from generating all-clears. Highlight unresolved additive origins and avoid unsupported dietary matches. |
| `mobile/src/profile/storage.test.ts` | New test exercising the existing local SecureStore interface, round trip, deletion and absence of network use. |
| `mobile/package.json` | The test command lists test files explicitly. Added the two new test files to test:logic so the complete suite and CI execute them. Compared the manifest after removing just this script and confirmed equality. package-lock.json is unchanged. |
| `docs/phase-2b3-review.md`, [phase-2b3-examples.json](phase-2b3-examples.json), [phase-2b3-screenshots/](phase-2b3-screenshots/) | Review, selected actual API fields and mobile presentation output, plus 13 unedited emulator captures listed below. |

## Presentation and trust boundaries

The card sits below the original rating and above personal alerts. It names unavailable energy, sugars, saturated fat or sodium, separates text availability from exhaustiveness, and shows sources, verification scope and unresolved conflicts. Numeric zero is available. Invalid, contradictory and withheld measurements are unusable. No confidence percentage or new score is calculated.

Details group observations by source and review state. Verification requires a supported field scope, a verified observation and a valid packaging review date. A source label remains a claim. The app distinguishes original and latest retrieval, packaging review and scheduled data review. Unknown dates stay unknown. The 180-day schedule never implies expiry. Conflicts identify affected fields without choosing a source.

Schema 1.0.0 and 1.1.0 are supported. With missing or unsupported evidence, the app uses the existing product and score data and leaves unsupported metadata unknown. Legacy clients still receive the same backend responses. The optional shadow line appears only in expanded development builds for a consistent pilot-1 assessment. It does not gate scores or alternatives.

**Score-copy audit.** The Result screen was the only renderer of the API reason. Six partial records described an unavailable nutrient as low, including the mayonnaise with missing sugar and five products missing saturated fat. The mobile explanation now qualifies incomplete information and retains high-nutrient warnings when the returned fact agrees with an available measurement. Of 88 partial ratings, 53 retained a measured high warning. Missing ingredients are called out separately. Unrated records no longer promise a photo submission flow. The method panel explains that zero adjustments cannot establish absence. The score ring, scale, category standing, search, history and alternatives continue to use existing numbers and verdicts. The raw API reason remains unchanged, so older clients can still display the misleading phrase.

## Emulator acceptance

Pixel 7 Android emulator, Expo Go 57.0.9, development build, 1080 × 2400. Manual barcode entry, search and history were exercised. The profile selections in these captures are synthetic test choices. The floating gear is Expo tooling. All links below are native captures.

| Scenario | Result | Observed |
|---|---|---|
| [Core fields and ingredient text](phase-2b3-screenshots/cookies.png) | Passed | Slurrp Farm Milky Choco Chip Cookies, 8906131685029, 49 Limit. Completeness here means four values and text only. |
| [Manufacturer provenance and expanded details](phase-2b3-screenshots/cookies-detail.png) | Passed | Unreviewed manufacturer observations, retrieval 21 Oct 2026, review scheduled 19 Apr 2027, no packaging verification inferred. |
| [Missing ingredients and dietary/allergen uncertainty](phase-2b3-screenshots/bread.png) | Passed | 100% Whole Wheat Brown Bread, 8901063338593, 91 Great. Ingredient gap and unknown peanut and vegetarian information visible. |
| [Missing core nutrient](phase-2b3-screenshots/mayonnaise.png) | Passed | Real mayonnaise, 8901030872693, 92 Great. Missing sugar and partial nutrition wording. |
| [Unknown verification and freshness](phase-2b3-screenshots/mayonnaise-detail.png) | Passed | Retrieval, packaging review and next review unknown. INS 385 origin unresolved. Soy is reported by the source in both lists. |
| [Partial score with supported warning](phase-2b3-screenshots/partial-high.png) | Passed | Manner wafers 0073935942400, 19 Avoid. High sugars retained and missing sodium named. |
| [Unknown rating](phase-2b3-screenshots/unknown.png) | Passed | Milk 0020357122682 shows Not scored and names all four missing fields. |
| [Conflict summary](phase-2b3-screenshots/conflict.png) and [expanded sources](phase-2b3-screenshots/conflict-detail.png) | Passed | A separate synthetic fixture for 8900000000012 contains competing Rice and Wheat observations. No real product was edited. Both sources remain unreviewed. |
| [Missing product](phase-2b3-screenshots/missing.png) | Passed | The ordinary isolated database returned HTTP 404 for 8900000000012 before the separate fixture was used. |
| [Network failure](phase-2b3-screenshots/offline-retest.png) | Passed | Removed the emulator's 8013 reverse mapping for a bundled demo barcode. Connection error and retry appeared. No fictional result. Mapping restored. |
| [Explicit demo](phase-2b3-screenshots/demo.png) | Passed | EXPO_PUBLIC_DEMO_MODE=true returned fictional Multigrain Digestive Biscuits 2000000000015, score 14 Avoid. Real history was hidden. |
| [Expanded text at 130%](phase-2b3-screenshots/large-detail.png) | Passed | Content wrapped, scrolled and remained readable. Restored font scale to 1.0. |
| Expand, collapse and accessibility semantics | Passed | Android UI hierarchy reported a clickable, focusable android.widget.Button. Details and Show less toggled. Expanded state is set in React Native. No clipping of the evidence card was observed at the checked sizes. |
| Profile persistence | Passed | Peanut and vegetarian test choices persisted after restarting Expo. |
| TalkBack speech, other devices, release build, camera scanning and physical-device smoke tests | Not Tested | No claim of coverage beyond the tested emulator and logic checks. |

The first Expo launch needed IPv4 localhost binding for ADB reverse. One early Expo session was killed with signal 9. Relaunch and subsequent result checks succeeded. The cause was not established. A development manifest asset warning appeared during initial startup. Captures show the actual rendering, including pack placeholders and developer overlays.

## Automated verification and preservation

| Check | Result |
|---|---|
| Backend virtual environment, python -m pytest -q with SCANBITE_TEST_ISOLATED_COPY pointing at the private baseline copy | 272 passed. One existing Starlette/httpx deprecation warning. |
| python -m ruff check app tests scripts | Passed |
| npm run test:logic | 38 passed, zero failures or skips. Includes stale product and alternative responses, cancellation, profile privacy, demo/API handling and evidence tests. |
| npm run typecheck | Passed. No standalone mobile lint command is configured. |
| SQLite integrity_check and foreign_key_check | Both baseline and mobile copies returned ok and zero foreign key violations. |
| Preservation | 930 product and 127 submission rows matched column for column. History retained 666 events, 127 retrievals, 28 original retrievals and zero verified products. |
| Catalogue regression | All 142 category/verdict/state cells matched Phase 2B.1. 922 real, 8 demos. Of 735 rated real products, 532 eligible, 115 provisional and 88 partial. 187 unknown. All 8 demos eligible. The 203 potentially affected grades are unchanged. |
| Full mobile presentation audit | Ran the actual presentation and alert functions across all 930 results. Inputs remained identical. No allergy or vegetarian all-clear was generated. Schema 1.0.0, 1.1.0 and a legacy fixture with evidence stripped were checked. |
| Legacy numerical comparison | The sorted JSON digest for product, score and rank was unchanged at `0be87c0877ad6e785e9202ff114dfc28188501f63daceee505e899822bef4217`. Scoring remains 0.2.1-draft. |
| Git | Diff whitespace checks passed. No dependency or lockfile changes. |

SHA-256 before and after matched for all protected files.

| File | SHA-256 |
|---|---|
| backend/data/products.db | `1928f355d06c000a2b9a5640af0eaa55aed7acd50c894655ef69de43cd6640de` |
| backend/data/catalogue.json | `81c50620b2e9c679f35659f4d6d1afbd339a3597f30265be1c16deb3ad9cc02b` |
| Phase 1C products.smoke.db | `63cdc3685e046e0d407abe914b9f9fe8c94c4322a3810127221e1ed35a198b10` |
| Phase 1C smoke-test-report.json | `1e10b91a095b7a282c27b3ce99ce8a1316f7df835a7ec731f4367fbf2798b9d6` |

The maintained files were read only. No migration or backfill ran on them. Phase 1C remains in `outputs/phase1c-20261212T145337004139Z` on port 8000. The emulator uses a separate copy at `outputs/phase2b3/mobile.db` on loopback 8013 and Metro 8083. OFF and seeding were disabled. The temporary conflict copy is `outputs/phase2b3/conflict.db`. Its server on 8014 and the explicit demo bundler on 8084 were stopped. Private database copies and logs are excluded from Git.

[API and presentation examples](phase-2b3-examples.json) use selected actual response fields with mobile view text. legacy1 is the pre-migration cookie response. legacy0 removes the optional fields from it. conflict is synthetic. Full captures are local in `outputs/phase2b3/responses.json`. Contains data from [Open Food Facts and contributors](https://world.openfoodfacts.org/) under [ODbL](https://opendatacommons.org/licenses/odbl/1-0/).

## Decisions for review

Suggested production wording includes “All 4 core nutrients available”, “Ingredient text missing”, “Based on partial nutrition information”, “Unknown — check packaging” and “Sources disagree on ingredients. Check the pack.” Keep the policy name and development line out of consumer builds.

Remaining limitations include heuristic keyword matching, possible misleading matches in compound phrases, overlapping declarations and traces, and reliance on documented source quality. The public observation list is bounded. The app cannot authenticate reviewers. Real-mode filtering of old scan history relies on the known bundled barcodes. Source unavailability, unsupported evidence and missing declarations cannot establish suitability.

**Phase 2C recommendation.** Prioritise multilingual ingredient and allergen parsing, eggless and negation handling, trace boundaries, ambiguous origins and dietary classifications. Use curated fixtures and independent review before expanding claims.

**Phase 2B.4 recommendation.** Review consumer wording, address the raw API explanation for legacy clients, test TalkBack and additional screen sizes, and define acceptance thresholds before any eligibility rollout. Keep reviewer permissions, authenticated workflows, formulation management and conflict adjudication separately tracked. No work on those phases has begun.
