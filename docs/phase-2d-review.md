# ScanBite Phase 2D engineering review

30 December 2026 · Local review only

**Decision.** Keep the five-point policy in the development lab. Direct suggestions reach just 88 of 922 real products. A higher rating can hide important trade-offs, and preparation and independent verification remain uncertain. Do not activate in production. This is an engineering evaluation without independent nutritional or clinical validation.

## Closure and scope

Reviewed the clean Phase 2B.4B branch, ancestry and changes from deb7769, including the hydrogenated-fat processing flag and preserved alert regression, dependency and data boundaries and 16 screened screenshots. Pushed only approved commit `15b2642530d3555e75d9a1abc040354dbdda8ca7` to [feature/phase2b4b-rating-eligibility](https://github.com/RakeshJunubala/ScanBite/tree/feature/phase2b4b-rating-eligibility). Remote SHA matched. [Actions 52774396075](https://github.com/RakeshJunubala/ScanBite/actions/runs/52774396075) passed backend and mobile-logic. Created `feature/phase2d-recommendation-intelligence` from that SHA after CI.

Local changes comprise 340f6fa (lab and engine), 0623dc9 (mobile and example fixtures), b36f321 (evaluation and captures) and this review. No Phase 2D push, merge, deployment, new public classification, warning correction, rating activation, scoring change or dependency update. Phase 1C remains open. No Phase 2E implementation.

## Audit

The [frozen comparison](phase-2b4b-comparison.jsonl) was reproduced byte-for-byte. The catalogue contains 922 real products in 24 named categories plus 156 uncategorized records within that 922. Snacks (216) and biscuits (144) illustrate how broad a single category can be. Eight samples remain separate.

| Real sources | Legacy | Controlled pilot-1 |
|---|---:|---:|
| Numerical rating | 735 | 532 |
| Category rank | 583 | 425 |
| Higher-rated alternatives | 586 | 416 |

Seven retained eligible products lost their last higher-rated alternative. Percentages changed for 343 retained ranks. The 203 formerly numerical withheld results comprise 115 with missing ingredients and 88 with partial nutrition. Another 187 already lacked ratings. Existing ranking requires at least eight peers including self, then rounds the share strictly below among other peers. Legacy alternatives use up to three higher scores in category. Controlled selection filters for public eligibility and matching stored scores first. Neither establishes use or formulation equivalence. Search matches name or brand with a default limit of 20. Legacy uses score order, controlled uses name and barcode. Product, search, rank and existing alternatives routes stay unchanged.

Non-null real measurements include 754 energy, 737 sugar, 677 saturated fat, 720 sodium, 396 fibre and 766 protein values. Presence alone cannot establish eligibility. No reliable structured preparation or serving conversion covers this catalogue. Existing local profile alerts operate on declarations, evidence and measured facts. Ingredient origins, missing declarations and verification remain potential gaps.

## Contract and selection

Only the explicit loopback lab mounts `GET /v1/products/{barcode}/recommendations?version=1.0.0`. It takes the isolated pilot-1 service, with OFF and samples disabled. Invalid barcode returns 400, missing or sample 404, unsupported version 406 and unavailable upstream 503. Normal application startup has no such route. Mobile requires a development build, explicit `EXPO_PUBLIC_RECOMMENDATIONS=1.0.0`, a configured API and demo off. Disable the flag and use normal startup for rollback. Older servers still display products. Unsupported comparisons stay unavailable. Explicit demo retains bundled alternatives.

[Examples](phase-2d-examples.json) pair source and response for pancake mix, cookies and an unknown source. The envelope carries version, policy, ranking, barcode, public source score or null, minimum, basis, subtype, purpose, state, limited and items. Each item embeds a public candidate without history, relation, subtype, points, changes, missing keys, limitations, family summary, repeat-line indicator and grouped count. No submission, private audit payload or user profile enters the response. The client checks source, versions, rating evidence, method, identity, basis class, arithmetic, completeness and disadvantages. Unknown or contradictory responses fail closed. It trusts the server's subtype and dry-form inference.

### comparability-1

Category gates name and formulation rules. Unknowns fail closed. Equal purpose and basis are mandatory. Identical subtype and category qualify as direct. Other supported combinations within the same purpose are adjacent. Only 233 real records were classified, including unrated sources.

| Purpose | Supported distinctions |
|---|---|
| Sweet biscuits | Filled chocolate, chocolate cookie, nut cookie, plain or fruit cookie, digestive, tea biscuit. Exclude wafers, savoury crackers and ambiguous names. |
| Seasoned noodles | Instant and seasoned Hakka separate. Require noodle and ingredient cues. Plain Hakka stays out. |
| Pasta | Seasoned kits and plain dry pasta have separate purposes. Reject sauces, soup and salad. |
| Breakfast | Chocolate cereal, corn flakes and muesli share ready cereal use. Plain oats and pancake mix each have their own purpose. |
| Condiments and spreads | Mayonnaise and tomato ketchup separate. Plain and chocolate peanut butter are adjacent. |
| Carbonated drinks | Require drink flag, carbonation evidence and recognized cola or citrus cues. Reject concentrates, powders and mixers. |
| Snacks and dairy | Potato and banana chips adjacent. Bhujia, butter, cheese slices, paneer and plain yogurt each separate. |

Compare foods per 100 g and drinks per 100 ml. For pasta, noodles and breakfast cereals require dry-form cues, at least 250 kcal per 100 g and no conflicting preparation language. Label the dry basis as inferred. This heuristic can misclassify unfamiliar wording. No as-served conversions. No catalogue edits.

### ranking-1

1. Cache real groups by SQLite connection revision in memory. Rebuild after local writes. Require full eligible public scores under 0.2.1-draft matching storage, exclude self and samples. Block unresolved conflicts and zero sodium alongside explicit salt from numerical comparisons. Sixteen eligible anchors met the caution rule. Rounding and data-entry causes remain unresolved.
2. An unrated anchor permits only same-type discovery with null points and no differences. Its withheld score stays absent. A rated pair needs at least the configured points and a measured favourable change. A smaller positive score gap is marginal. No positive gap or no measured gain fails the gate.
3. Compare only shared measurements. Candidate minus source gives signed change. Divide by a nonzero source for signed percent change times 100. Missing pairs are named separately. Lower sugar, sodium, saturated fat and energy or higher fibre and protein count as favourable directions. Opposite movements are trade-offs. These engineering directions make no personal health claim.
4. Sort direct first, then point gain descending, favourable count descending, trade-off count ascending, available comparisons descending, scheduled review before unknown and barcode ascending. Discovery has no gain or nutrient ordering. Collapse exact families keeping the first, then stably move repeat product lines behind other lines within each relation. Reserve one adjacent place if otherwise crowded out. Apply the 12-item cap and 160,000-byte serialized item budget after filtering. The small envelope is additional. Return a limited flag for truncation.
5. Family evidence requires normalized brand and name after pack-token removal, matching normalized ingredient declaration and entire nutrient vector. Missing identity falls back to barcode. Matching declarations are relatively strong evidence of duplication, never proof of physical identity. MAGGI 70 g and 280 g collapse once at five points. Parachute coconut oil also matches but lies outside policy. Different flavours, missing nutrient fields, 85 g versus 250 g mayonnaise discrepancies and ambiguous multipacks remain separate. Hellman's and Hellmann's real mayonnaise spelling variants share line priority. Different facts still prevent collapse. No record was merged or deleted.

## Impact

[Aggregate results](phase-2d-impact.json) and [2,790 per-barcode threshold rows](phase-2d-results.jsonl) include all 930 products at each minimum. Counts below exclude discovery, demo and local filtering. Direct and adjacent source counts overlap.

| Minimum | Sources | Direct / adjacent sources | Items direct / adjacent | Categories | Lost vs 416 | Without numerical | Mean / median points | Items with trade-offs |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 146 | 132 / 102 | 637 / 537 | 10 | 270 | 776 | 17.43 / 8 | 925 |
| 5 | 132 | 88 / 95 | 307 / 526 | 9 | 284 | 790 | 25.95 / 22 | 625 |
| 10 | 127 | 62 / 95 | 177 / 446 | 9 | 289 | 795 | 32.91 / 28 | 453 |

Mean returned numerical counts across all real sources were 1.273, 0.903 and 0.676 respectively. Among eligible anchors the means were 2.207, 1.566 and 1.171. All medians were zero. Point ranges were 1–94, 5–94 and 10–94 with 95th percentiles 61, 85 and 87. No newly covered numerical sources. Demo coverage moved from three legacy and three controlled to zero in this real-only route.

At five, 244 previously covered anchors lacked a supported match, 12 had insufficient evidence and 28 failed the improvement gate. Across all 532 eligible anchors the corresponding empty counts were 341, 16 and 43. Of 833 returned pairs, 471 lacked at least one comparison. Separately, 52 unrated products had 438 browse-only options at each threshold. At five, 826,864 ordered pairs fell outside comparable groups, 14,736 were blocked at source, 2,311 failed candidate evidence, 919 failed discovery scope, 2,079 were not higher, 684 were marginal, five lacked a measured gain, one duplicated a family and 292 exceeded the count limit. Pair counts include discovery. See category counts in the aggregate report.

Five points removes small gaps including the remaining dairy swaps. Ten loses five more sources and 26 more direct opportunities. One preserves more direct options but permits single-point differences. Keep five configurable for review. No validated health threshold or coverage quota is implied.

## Mobile and privacy

The existing Result screen mounts a barcode-keyed comparison section. Cleanup suppresses late successes and failures. Retry keeps the source visible. Cards show images where available, eligible ratings, points, measured change, adverse directions and uncertainty. Expand for side-by-side values, missing comparisons, verification limitations and local warnings. Browse-only cards show facts. Separate messages cover no match, evidence gaps, no gain, local exclusion, unavailable source rating and failed requests.

Only barcode and contract version are requested for comparisons. Existing local warning logic excludes diet or allergy warnings, retains unresolved cases with a check-pack notice, and never certifies compatibility. Source claims, absent declarations and unknown additive origins confer no clearance. Existing public warnings and SecureStore behaviour remain unchanged. Overall preserves the engine order. Lower sugar, lower sodium, higher fibre and higher protein reorder visible candidates stably within each group, missing last. No condition-specific advice or sponsorship.

Fictional peanut and combined peanut/vegetarian profiles each retained 751 numerical items across 125 sources and emptied seven lists. Vegan retained 458 across 127, emptying five. The cap may omit other candidates. These results describe local alerts, not verified suitability.

## Manual review of 35 real sources

[Inspection records](phase-2d-inspection.json) preserve the previous lists and each new comparison. Counts below are legacy / controlled / new before local filtering. B denotes browse-only. Observations address the leading option or the exclusion decision. Across these cases, verification and profile compatibility remain unconfirmed. No duplicate collapse occurred in these returns except the Yippee case. Review the fictional results by barcode in the replay for local exclusions. No professional label authentication was performed.

| Barcode | Source | Counts | Engineering observation |
|---|---|---|---|
| 8901063004139 | Good Day chocolate | 3/3/12 | Direct ragi cookie +41. Sugar 33.4 to 22.4 g, saturated fat 14.1 to 3.1 g, sodium 204 to 260.4 mg. Fibre unavailable. |
| 8906131685029 | Milky Choco Chip | 3/2/0 | Both remaining score gains only three points. |
| 7622202225512 | Original Oreo | 3/3/12 | Filled type. Ragi +43 adjacent only, less sugar, fibre unknown. |
| 8906009079165 | Unibic chocolate chip | 3/3/8 | Direct +37 with more sodium despite less sugar. |
| 8901058000252 | MAGGI Masala | 3/3/9 | Veg Atta +7 lowers sodium but also protein. Dry inference. |
| 8901725005986 | Yippee Masala | 3/3/12 | Instant +8 with less protein. Grouped MAGGI packs, Hakka separate. |
| 8901058000269 | MAGGI 280 g | 3/3/4 | Adjacent seasoned Hakka +89, lower sodium, fibre unknown. |
| 8901058000290 | MAGGI 70 g | 3/3/4 | Same declaration and adjacent results. No gain between sizes. |
| 8901595851218 | Veg Hakka | 3/3/0 | No seasoning support for instant comparisons. |
| 8901499008244 | Chocos Moons & Stars | 3/3/12 | Chocos +16 with more sodium. No oats substitution. |
| 8901499008183 | Corn Flakes | 3/3/10 | Muesli +52 is adjacent. Fibre up, saturated fat up. |
| 8904335604150 | Millet Muesli | 3/3/0 | Ready cereal pool fails improvement gate. |
| 8901030872693 | Real mayonnaise | 0/0/5 B | Sugar missing. Browse only, no recovered rating. |
| 8906002000494 | FunFoods mayonnaise | 3/3/2 | Eggless +8, less energy and saturated fat, more sugar and sodium, less protein. Pack differences unresolved. |
| 8901058016222 | Pichkoo ketchup | 1/0/0 | No supported higher ketchup. |
| 8906006783058 | D-lite ketchup | 3/3/2 | Pichkoo +33, less sugar and less protein. |
| 3948764012273 | Coca Cola | 3/3/4 | Diet Coke +24, less sugar per 100 ml. Fibre unavailable. |
| 3948764032271 | Sprite | 3/3/11 | Cola +29 adjacent, lower sugar. Different flavour. |
| 8904132975408 | Campa Cola | 3/3/4 | Cola +26, lower sugar and energy. No compatibility inference. |
| 8901262010016 | Amul pasteurized butter | 3/3/0 | No qualifying butter after evidence checks. |
| 8901262010320 | Amul Butter | 3/3/0 | Zero sodium with salt in text. Decline comparison. |
| 8901262020015 | Cheese slices | 3/3/0 | Two-point gap below minimum. |
| 8901491101844 | Lay's potato chips | 3/3/8 | Direct +35, less sodium but more sugar and energy. |
| 8904004400014 | Bhujia Sev | 3/3/0 | No qualifying bhujia. Chips excluded. |
| 8901242112303 | Bambino Spirali | 0/0/0 | Score 100. No higher plain dry pasta. |
| 8901058003079 | Pazzta Cheesy Tomato | 3/3/2 | Kit +17, less sodium, higher saturated fat and less fibre and protein. |
| 8906131681120 | Multigrain Fusilli | 1/1/0 | Four-point gain too small. |
| 8908006217083 | Banana Choco-Chip pancake mix | 3/3/3 | Classic +21, less sugar but more sodium and energy. |
| 8908006217090 | Chocolate Millet pancake mix | 3/3/2 | Classic +12, more saturated fat and energy, less protein. |
| 8908006217915 | Classic Millet pancake mix | 3/3/0 | No qualifying pancake mix. Other cereals excluded. |
| 7622202225598 | OREO | 3/0/9 B | Ingredients missing. Same-type discovery only. |
| 8901030735097 | Vanilla Ice Cream | 2/0/0 | Missing ingredient information and unsupported subtype. |
| 89000816 | Happydent | 0/0/0 | Unknown rating, no supported discovery. |
| 8901030980053 | Crunchy peanut butter | 3/3/4 | Natural +32, more saturated fat and energy, less fibre. Fictional peanut warnings remove all four. |
| 8901063093287 | Good Day Cashew | 3/3/0 | Salt and zero sodium require review. No replacement claim. |

## Emulator evidence

Pixel 7, Expo Go, disposable loopback backend, fictional local selections. The linked native PNGs are full frames or privacy crops excluding profile details and history. Some captures precede the final storage consistency assertion, which did not change catalogue results. The evidence message was recaptured with final wording.

| Scenario | Status | Screenshot and observation |
|---|---|---|
| Direct, meaningful gain, uncertain compatibility | Passed | [Cookie](phase-2d-screens/direct.png) shows +41 and a pack check. |
| Nutrients and trade-offs | Passed | [Expanded](phase-2d-screens/nutrition.png) shows higher sodium and missing fibre. |
| Optional order | Passed | [Lower sodium](phase-2d-screens/sodium.png) changes the first card. |
| Adjacent alternatives | Passed | [Related cookie](phase-2d-screens/adjacent.png) stays separate. |
| Duplicate filtering | Passed | [MAGGI](phase-2d-screens/duplicate.png) labels one grouped pack after expanding the list. |
| Local filtering | Passed | [Filtered](phase-2d-screens/filtered.png) avoids claiming global absence. |
| Missing source rating | Passed | [Mayonnaise](phase-2d-screens/discovery.png) has no relative points. |
| No eligible alternatives | Passed | [No match](phase-2d-screens/nomatch.png), [no gain](phase-2d-screens/nogain.png), [insufficient evidence](phase-2d-screens/evidence.png). |
| Legacy API | Passed | [Legacy server](phase-2d-screens/legacy.png) retains nutrition with comparisons unavailable. |
| Unsupported schema | Passed | [Synthetic version 99](phase-2d-screens/unsupported.png) suppresses results. |
| Network failure | Passed | [Connection closed](phase-2d-screens/disconnect.png) and [HTTP 500](phase-2d-screens/failure.png) show retry. |
| Stale requests | Passed | [First source](phase-2d-screens/pending.png) delayed seven seconds. [Newer source](phase-2d-screens/stale.png) retained unsupported state after the earlier success arrived last in the fixture log. |
| Explicit demo | Passed | [Fictional product](phase-2d-screens/demo.png) uses bundled data. |
| Increased font | Passed | [145% scale](phase-2d-screens/fontcard.png) wraps text, with horizontally scrollable ordering controls. |

Checked touch expansion, scrolling, wrapping, button roles and selected or expanded states in code. No observed card text truncation. Restored 1.0 font scale and fictional profile. Stopped temporary services. Physical device, release build and TalkBack spoken output **Not Tested**.

## Verification and reproducibility

From backend with the existing virtual environment and mobile dependencies, use a disposable migrated copy under outputs/phase2b4b. The lab reads it into memory. Keep the original catalogue, database and Phase 1C environment separate. The test environment here used DATABASE_PATH=:memory:, OFF_ENABLED=false, SEED_SAMPLES=false and SCANBITE_TEST_ISOLATED_COPY=../outputs/phase2b2/baseline.db.

```text
python -m scripts.verify_ratings ../outputs/phase2b4b/recommendations.db ../outputs/phase2d/regression
python -m scripts.evaluate_recommendations ../outputs/phase2b4b/recommendations.db ../outputs/phase2d/replay
python -m scripts.recommendation_lab ../outputs/phase2b4b/recommendations.db --minimum 5 --port 8025
```

Use the last command only for interactive review. For the emulator, reverse the chosen port and point the development client at http://127.0.0.1:8025. Fault tests used temporary loopback handlers for version 99, 500, connection close and a delayed response. No fault routes ship.

- **Passed** · Ruff check app scripts tests, Ruff format check on all five changed Python files, pytest 425 passed. One existing Starlette TestClient/httpx deprecation warning. Mobile npm run typecheck and npm run test:logic passed 59 with zero skipped. Git whitespace and JSON parsing passed. Mobile has no configured standalone formatter. Reviewed changed TS/TSX layout and whitespace.
- **Passed** · Synthetic cases cover prepared and dry pasta, oats isolation, drinks, missing fibre, zero denominators, trade-offs, score mismatch, changed formulation, duplicate ordering, cache invalidation, demo exclusion, initially fetched versus cached results, disabled route, unsupported schema, local-only requests, withheld candidates, unknown allergy compatibility and preference ties.
- **Passed** · All 930 default, controlled and rollback product checks and mobile decoding in each mode. Stored scores unchanged. All 861 measured high facts retained (857 real, four sample). Default warning digest and controlled warnings matched. Replayed comparison SHA-256 `3722cd808b8eccb17505e99ad9e0dd3d5d47147f4dbce8fa33cd11a1210a031e`. All 142 frozen eligibility cells matched.
- **Passed** · SQLite integrity ok and foreign-key checks empty on isolated copies. All 930 product and 127 submission rows matched the baseline and all 666 events matched the migrated reference. No writes to maintained data.
- **Passed** · All 930 evaluated at three thresholds, including sample exclusions. At five, 922 HTTP bodies matched the engine and decoded on mobile. All eight sample requests returned 404.

| Preserved file | SHA-256 |
|---|---|
| backend/data/products.db | 1928f355d06c000a2b9a5640af0eaa55aed7acd50c894655ef69de43cd6640de |
| backend/data/catalogue.json | 81c50620b2e9c679f35659f4d6d1afbd339a3597f30265be1c16deb3ad9cc02b |
| Phase 1C products.smoke.db | 63cdc3685e046e0d407abe914b9f9fe8c94c4322a3810127221e1ed35a198b10 |
| Phase 1C smoke-test-report.json | 1e10b91a095b7a282c27b3ce99ce8a1316f7df835a7ec731f4367fbf2798b9d6 |
| Isolated recommendations.db | d4246b0cdd47037a94c1d74c9ec28311053f3f2803173f51a70f5bf178a4c561 |

[Performance](phase-2d-performance.json) across the 922 real routes with FastAPI TestClient includes empty responses. Cold index 429 ms. Warm selection and ranking including serialization p95 were 0.209 and 1.225 ms. End-to-end in-process median 2.095 ms, p95 8.105 ms, maximum 436.593 ms including cold start. Body median 221 bytes, p95 44,175, maximum 61,850. This excludes device rendering, image downloads and network transit.

## File inventory and next review

| Files | Role |
|---|---|
| backend/app/comparability.py | Type, purpose, basis and family rules |
| backend/app/recommendations.py | Eligibility, measures, ordering, cache, bounds and empty states |
| backend/scripts/recommendation_lab.py | Opt-in isolated API |
| backend/scripts/evaluate_recommendations.py | Baseline replay, thresholds, performance and fictional profile analysis |
| backend/tests/test_recommendations.py | Engine and route regression fixtures |
| mobile/src/config.ts, mobile/src/api/client.ts | Development gate and generic request |
| mobile/src/api/recommendations.ts, mobile/src/api/recommendations.test.ts | Contract validation, local ordering, filters and regression tests |
| mobile/src/components/Recommendations.tsx, mobile/src/screens/ResultScreen.tsx | Cards, controls, retries and screen integration |
| mobile/package.json | Register the new test file only. No dependency or lockfile change. |
| docs/phase-2d-{impact,performance,examples,inspection}.json, docs/phase-2d-results.jsonl | Aggregate, timing, contract fixtures, manual set and per-source replay respectively |
| docs/phase-2d-screens/ | All 18 PNGs linked above |
| docs/phase-2d-review.md | This report |

**Remaining risks.** Sparse direct coverage, inferred preparation basis, repeated product lines, label inconsistencies and incomplete allergen evidence limit trust. Even a large gap can end at an Avoid rating. No unresolved automated failure was observed. For Phase 2E, prioritize comprehension tests for trade-offs and browse-only results, a clearer visual hierarchy for weak absolute ratings, preference discoverability, large text and spoken navigation on physical devices. Seek separate evidence and professional review before expanding rules or enabling production.
