# ScanBite Phase 2C.3 review

**Ready for local review. Keep the assessments in shadow mode.** Only two of the 930 products changed shadow status. Both changes recover explicit lactose wording. The existing mobile warnings, rankings and scores are unchanged. There are still 271 direct warning differences to review before contemplating any replacement.

## Closure, recovery and commits

The accepted Phase 2C.2 branch `feature/phase2c2-dietary-allergen-intelligence` is on origin at `db43ffb8fe5678cd03f900d6fc50a4d24eeea106`. Rechecked the remote SHA and both successful jobs, backend and mobile-logic, in [Actions run 52111535575](https://github.com/RakeshJunubala/ScanBite/actions/runs/52111535575). The nine-file closure review covered the versioned models, lexical rules, 14 real and 30 synthetic cases, the reports and the distinction between public catalogue text and private history. Verified the 369 backend and 38 mobile test baseline before the push.

Created `feature/phase2c3-mobile-ingredient-intelligence` from that verified SHA. On resumption HEAD was still the base, with seven modified files, nine untracked implementation/report files and nothing staged. The API, mobile panel, initial tests, native captures and first audit were present. Replayed the original diagnostics and register byte for byte before extending them. Finished the two parser cases, grouped analysis, reproducible verification, layout correction, screenshot selection and documentation. No merge, deployment or 2C.3 push.

| Local commit | Scope |
| --- | --- |
| `ed18ce8` | Opt-in API, shadow recovery, API tests and synthetic server |
| `3dcaec6` | Paired audit, replay tools, actual responses and measurements |
| `6fbbbdf` | Mobile review, local ordering, defensive handling and text scaling |
| Final documentation commit | This review and 21 native PNGs listed below |

## API and mobile behavior

The standard lookup continues to return ProductResult. Only an explicit request such as `GET /v1/products/8906131685029?review=true` requests the additional `declaration_review` field. The handler uses the same validated, sanitized lookup and only that product's history. Stored, first external and cached lookup use this path. The first external lookup test uses a deterministic fake source. No live external fetch was needed. Search, alternatives and submissions have no new fields. Review generation skips declarations over 8,192 characters, more than 512 signals or more than 64 provenance entries. No catalogue pass runs in the handler.

The public envelope uses schema 1.0.0, ingredient schema 1.0.0, vocabulary 0.2.0 and assessment policy declarations-0.1.1. Mobile accepts declarations-0.1.0 too. Existing evidence 1.0.0 and 1.1.0 and eligibility pilot-1 are unchanged. Original wording, Unicode offsets, order, parent links, normalized identities, additive IDs, explicit quantities, origin basis and unresolved observations remain available. Separate signal indices identify ingredients, claims, conflicts and direct, declared, trace and facility evidence. Provenance projects source, verification, match and dispute status. Local event IDs, reviewer references, URLs from private history, paths and submission details do not enter this projection. Ordinary public product fields retain their existing semantics.

The review requires all three conditions in mobile config.

- React Native development mode is active.
- `EXPO_PUBLIC_DECLARATION_REVIEW=true` is set at bundle time.
- The app is in real API mode.

A production build with the flag set still fails the development check. The gate controls the query and the review card. There is no code path that makes these results authoritative. The existing profileAlerts function continues to produce the original alerts above the panel. Only their IDs order matching categories locally. No selections enter network requests, analytics, history or the reports. The review endpoint is a generic opt-in API, not an authorization boundary. Anyone able to query that backend can request generic assessments. No release binary was tested.

The decoder checks the product barcode, exact original text, versions, shadow mode, code-point slices, parent order, quantity basis, signal and result indices, declaration kinds and consistency of positive and absence states. Missing or unsupported data shows details unavailable while the existing result survives. The existing keyed route and request-generation checks reject stale results, alternatives and history updates. Long ingredient lists are paged and evidence excerpts expand. Unknown quantities remain absent. An isolated minimum height replaces a fixed height for the two-line alternatives title. Long names still intentionally ellipsize.

**Proposed wording for future approval.** Show the source first, for example “Manufacturer reports vegetarian. Independent verification unknown.” Follow with “Ingredient check unknown. Some origins are unclear.” For a conflict, show the claim and the conflicting ingredient together. Use “Possible facility contact” separately from “Listed ingredient”. Use “None declared in the available information. This cannot rule out an allergen.” Avoid reassurance based on missing data.

## Lactose correction and impact

The underlying parser preserves malformed groups as unresolved. The old assessment skipped the entire group even when a standalone lactose token survived intact. The new opt-in assessment retains each damaged slice and adds a separate sourced observation. No quantity, ingredient parent, manufacturing origin or laboratory result is inferred. The frozen 2C.2 assessment entry point remains available for comparison.

| Record | Original unresolved slice | Positive span, zero-based and end-exclusive | Finding |
| --- | --- | --- | --- |
| 8901063014145 Vita Marie Gold | [60,196) | [131,145) EDIBLE LACTOSE | Wrong closing bracket after MILK & EDIBLE LACTOSE inside milk products. |
| 8901491003124 West Indies' Hot 'n' Sweet Chilli | [333,341) | [333,340) Lactose | Extra close after a standalone item following cocoa solids. |

Both full input strings and their retained malformed observations are in the [actual responses](phase-2c3-examples.json). Recovery requires an unbalanced observation, previous list separators and one of the two local forms. It rejects leading negative, facility, precautionary and nutrition markers and unsupported suffixes. These intentionally narrow guards can miss other genuine positives. Neither milk alone nor a generic damaged lactose fragment qualifies. Tests cover both exact slices and seven negative or ambiguous cases.

The old and new assessments were compared across all four diets and nine allergen categories on 930 products. Only these two lactose statuses moved from unknown to contains. Real lactose went from 2 to 4 contains and 917 to 915 unknown. None declared remained 3 and may contain remained 0. All demo statuses stayed unchanged. Existing public classifications did not move.

## Warning differences and high-risk review

The [full register](phase-2c3-warnings.jsonl) has 1,640 baseline difference rows from all 922 real products. It compares the installed mobile rules using a synthetic all-options profile. It includes upgrades and new distinctions as well as potential downgrades. All original legacy alerts, baseline shadow results, source texts and categories were checked against the replay. The paired fields `after_status` and `still_downgrade` retain the original comparison. Candidate spans include keyword and enclosing observation slices. Tag-only findings use the record fields without invented spans. The [diagnostics](phase-2c3-diagnostics.json) retain baseline counts and separate policy groups. The top-level counts and taxonomy refer to the original pass.

Downgrade means a warn moving below contains or incompatible, or a caution moving below may contain. Diet unknown after an existing precaution counts as a possible loss even when uncertainty is warranted. “Direct” here means an existing allergen or intolerance warn, including tag and keyword rules. It does not establish physical presence.

| Measure | 0.1.0 | 0.1.1 |
| --- | ---: | ---: |
| Potential downgrades | 1,401 | 1,399 |
| Distinct products | 445 | 445 |
| Existing warn | 343 | 341 |
| Existing caution | 1,058 | 1,058 |
| Direct warning differences | 273 | 271 |
| Result unknown | 1,397 | 1,395 |
| Result may contain | 4 | 4 |

Of the 1,399 remaining candidates, 1,058 cautions and 337 warnings become unknown and four warnings become possible exposure. By category there are 311 vegetarian, 314 eggetarian, 246 Jain, 172 vegan, 277 lactose, 39 peanut, 16 soy, 10 tree nut, 10 gluten and 4 sesame. No egg downgrade was detected. Wheat and milk protein have no standalone legacy comparator.

The remaining direct cases comprise 235 lactose, 12 soy, 10 gluten, 7 tree nut, 4 peanut and 3 sesame. Reviewed the direct keyword and tag patterns, including the 36 non-lactose cases and both explicit lactose misses. The other lactose cases were grouped by dairy wording and source tags. This is pattern review. Individual package truth remains unadjudicated. Preserve all original warnings.

| Primary triage cause after correction | All | Direct | Reviewed evidence and action |
| --- | ---: | ---: | --- |
| Taxonomy difference | 312 | 235 | 8901262150088 milk wording does not quantify lactose. 8906131685029 tree nut traces trigger a peanut precaution. Keep the source wording and distinguish the categories. |
| Potential new false negative | 17 | 17 | 8901499009708 has SOY&MILK inside damaged grouping. 8901063016873 has a damaged wheat flour expression. Verify pack text before changing alerts. |
| Missing vocabulary | 6 | 6 | 8908005144359 Soy crisps and 8901207040337 botanical oil wording need derivative and spelling review. |
| Parser or declaration boundary | 28 | 4 | 8904071700024 lists peanut and soy in a factory clause. Separate facility exposure from direct tags. 0793591862453 illustrates dietary matching across trace wording. |
| Requires external evidence | 7 | 7 | 8901071706834 unspecified malt grain and 8901262152211 almond flavour need source clarification. |
| Genuine uncertainty | 974 | 1 | 89080153 has generic nuts. 0070970474088 has legacy additive precautions. Do not infer an exact source. |
| Confirmed existing text-match false positive | 5 | 1 | 8904132975408 matches til in Tilak Marg at [246,251). 8901192001207 matches 120 at [666,669) in a contact number, affecting four diets. Confirmed spurious text matches do not prove ingredient absence. |
| Unresolved | 50 | 0 | 09141209 gelatine needs explicit source and policy review. |
| Conflicting evidence | 0 | 0 | 8904335604150 has a vegan claim and honey, a visible conflict outside the downgrade subset. |

Proposed bounded corrections for later review include “Sesame information unclear. Check the ingredients on the pack” for the address match, “Additive identity unconfirmed. Check the pack” for the phone number and “Dairy reported. Lactose content unknown” for dairy-only evidence. No public correction was applied. The two recovered lactose spans are the only individually corrected shadow rows. The other 271 direct and 1,128 remaining rows require review.

## Dietary unknowns and taxonomy

Counts overlap. Missing source claims are context gaps and do not independently force incompatibility. The compound measure counts unresolved children or unresolved text with brackets, a proxy for review rather than proof of a parsing defect.

| Among unknown real records | Vegetarian | Vegan | Eggetarian | Jain |
| --- | ---: | ---: | ---: | ---: |
| Unknown | 873 | 658 | 876 | 743 |
| Missing list | 256 | 256 | 256 | 256 |
| Unresolved identity | 606 | 392 | 609 | 481 |
| Origin uncertainty | 483 | 297 | 486 | 371 |
| Compound or bracket gap | 526 | 327 | 529 | 411 |
| Outside policy vocabulary | 594 | 386 | 597 | 464 |
| No recognized dietary tag | 573 | 447 | 575 | 497 |
| Relevant unverified claim | 300 | 2 | 300 | 0 |
| Practice-specific uncertainty | 0 | 0 | 0 | 6 |
| Other limitations | 77 | 44 | 77 | 57 |

300 distinct products have a relevant source claim despite unknown compatibility. Vegetarian and vegan claims can inform the limited eggetarian comparison without implying a specific eggetarian certification. No matching claim here had independent packaging verification. 359 real records have additive observations with unknown or multiple possible origins. There are 824 recognized references of unknown origin, 192 with multiple possible origins and 354 unresolved references of unknown origin on real products. Counts exclude demo records. The original 360 unresolved codes and 231 additive discrepancies across the full catalogue remain under review.

| Baseline contains | Ingredient only | Declaration only | Both | Nested ingredient subset |
| --- | ---: | ---: | ---: | ---: |
| Milk protein source 221 | 1 | 75 | 145 | 40 |
| Lactose 2 | 2 | 0 | 0 | 1 |
| Egg 3 | 0 | 0 | 3 | 0 |
| Wheat 167 | 90 | 24 | 53 | 28 |
| Gluten cereals 204 | 3 | 61 | 140 | 28 |

Ingredient only includes named derivatives. Declaration includes explicit clauses or product tags. All three egg records (8901063362710, 8901063365933, 8901063365964) have both types. Mayonnaise alone cannot establish egg. The wheat group is narrower than gluten cereals, and a gluten tag cannot establish wheat. MAGGI 8901058000269 has both wheat and gluten declarations. 8904071700024 has wheat facility wording and a gluten tag. The two original lactose positives are 8901491503051 and 8901491504782. The two additional positives are documented above. Sparse data, conservative term sets, multilingual labels, incomplete compounds and OCR all limit coverage. See [2C.2 taxonomy references and policy definitions](phase-2c2-review.md). Neither label counts nor hand-reviewed fixtures measure clinical accuracy.

## API measurements

The [verification report](phase-2c3-verification.json) records uncompressed FastAPI JSON response bytes and local median and p95 milliseconds for history lookup, interpretation and public projection on an in-memory backup. Five warmups precede 100 measurements per product. Transport, ordinary product lookup, JSON encoding and device rendering are outside the timing. Values depend on host load.

| Barcode | Plain bytes | Review bytes | Median ms | p95 ms |
| --- | ---: | ---: | ---: | ---: |
| 8901058000269 | 6647 | 33653 | 2.765 | 3.894 |
| 8901063014145 | 4163 | 14784 | 0.770 | 0.950 |
| 8901063338593 | 2738 | 6615 | 0.231 | 0.251 |
| 8901262150088 | 2840 | 7246 | 0.371 | 0.413 |
| 8901491003124 | 3984 | 24415 | 1.984 | 3.335 |
| 8904071700024 | 3467 | 20197 | 1.740 | 2.602 |
| 8904335604150 | 3806 | 21904 | 1.742 | 2.259 |
| 8906131685029 | 4795 | 20561 | 1.802 | 2.072 |

## Pixel 7 emulator evidence

Used Expo Go on Pixel_7, emulator-5580. The first pass used a separate disposable backend on 8015 and a memory-only synthetic service on 8016. The resumed policy ran on loopback 8017 with Metro 8089 and a new disposable backup. OFF and demo seeding were disabled. The explicitly separate demo run used the bundled samples. Earlier native captures were checked again alongside the resumed captures. No profile selections appear in the 21 committed files. Local-only names below live under ignored `outputs/phase2c3/`.

| Scenario | Result | Native capture or check |
| --- | --- | --- |
| Expand, collapse, scroll, compound and unknown basis | Passed | [Cookies](phase-2c3-screens/cookies.png), [original text](phase-2c3-screens/original.png), [collapsed after retest](phase-2c3-screens/alt-fixed.png) |
| Complete ingredient list and explicit product quantity | Passed | [Dried potato 48%](phase-2c3-screens/quantity.png) |
| Unknown additive origin | Passed | [471](phase-2c3-screens/origin.png) |
| Unresolved wording and manufacturer dietary claim | Passed | Synthetic 00000017 [wording](phase-2c3-screens/unresolved.png), [manufacturer](phase-2c3-screens/manufacturer.png) |
| Unknown compatibility and contradictory dietary claim | Passed | [Unknown](phase-2c3-screens/diet-final.png), [vegan and honey](phase-2c3-screens/conflict-final.png) |
| Direct presence, trace and facility | Passed | [Milk](phase-2c3-screens/milk.png), [tree nut traces](phase-2c3-screens/tree-trace.png), [facility](phase-2c3-screens/facility.png) |
| Milk protein versus lactose | Passed | [Unknown lactose](phase-2c3-screens/lactose.png), [recovered explicit wording](phase-2c3-screens/recovered.png) |
| Missing list | Passed | [Bread](phase-2c3-screens/missing.png) |
| Legacy warning beside review and profile persistence after restart | Passed | Local only `comparison.png`, `persistence.png` with fictional profile |
| Missing optional fields and legacy fallback | Passed | Synthetic 00000024, local only `legacy-top.png`, `legacy.png` |
| Malformed quantity fallback | Passed | Synthetic 00000031, local only `malformed-top.png`, `malformed.png` |
| Network failure and explicit demo separation | Passed | [Network disconnected](phase-2c3-screens/offline.png), [fictional demo](phase-2c3-screens/demo-large.png) |
| Increased text size 1.45× | Passed | [Compound layout](phase-2c3-screens/large.png), [resumed panel](phase-2c3-screens/large-after.png) |
| Alternative title clipping | Passed after fix | Initially clipped in [focus capture](phase-2c3-screens/focus-large.png). [Retest](phase-2c3-screens/alt-fixed.png) shows both lines with intended ellipsis. |
| TalkBack focus, keyboard activation and control semantics | Passed | [Focus](phase-2c3-screens/focus-large.png), [activated diet tab](phase-2c3-screens/talkback-activate.png). Buttons expose expanded state and tabs expose selection. |
| TalkBack spoken output | Not Tested | Existing headless emulator launched with -no-audio. Focus checks cannot verify speech. |
| Physical Android and release build | Not Tested | Phase 1C remains open. |

Font scale restored to 1.0 and TalkBack restored to its original disabled state. Expo warned about offline manifest assets. Some product images used placeholders. The review panel and captured controls rendered. No end-to-end screen-reader certification is claimed.

## Tests, artifacts and preservation

- Full backend pytest with the isolated legacy copy configured passed 382 tests. One existing Starlette TestClient httpx deprecation warning. All 47 mobile logic tests and TypeScript passed.
- Ruff lint passed for app, tests and scripts. All eight changed Python files passed formatting. Repository-wide formatting reports 26 untouched files requiring formatting. No unrelated reformatting was done. Git whitespace checks passed.
- All 930 paired HTTP lookups matched the ordinary service result exactly with the extra field removed. All 930 decoded in the actual mobile decoder. First-fetch/cache tests cover both evidence schema generations. Source privacy, fallback, conflicting evidence, local ordering, stale success/failure, production gate, missing evidence and support indices are tested.
- The full public alert objects for all options on all 930 records matched both plain and enriched products and the saved original capture. SHA-256 `5f873206bcbc0796382d82667efbdfada3d3a47012a57aec3b48830f5a46bbf4`. The fetch test checks the only extra query value, headers and absence of a request body.
- SQLite integrity and foreign-key checks passed on the isolated baseline, verified copy, catalogue copy and both emulator copies. All 930 products and 127 submissions matched, as did all 666 events on migrated copies and 142 eligibility cells. The ordered product, score and rank digest remained `0be87c0877ad6e785e9202ff114dfc28188501f63daceee505e899822bef4217`. The alternatives regression also passed.
- Reviewed output screenshots, temporary databases, logs, original alerts, baseline reports, fixtures and generated cache. The isolated synthetic server uses in-memory records. Temporary copies, caches, logs, contact sheets and profile-bearing captures stay ignored. The register preserves public catalogue wording including occasional commercial contact and licensing text. No private submission details, event identifiers, reviewer fields or personal selections were exported. Preserve the catalogue attribution when redistributing these extracts.

| Protected file | Unchanged SHA-256 |
| --- | --- |
| backend/data/products.db | `1928f355d06c000a2b9a5640af0eaa55aed7acd50c894655ef69de43cd6640de` |
| backend/data/catalogue.json | `81c50620b2e9c679f35659f4d6d1afbd339a3597f30265be1c16deb3ad9cc02b` |
| Phase 1C products.smoke.db | `63cdc3685e046e0d407abe914b9f9fe8c94c4322a3810127221e1ed35a198b10` |
| Phase 1C smoke-test-report.json | `1e10b91a095b7a282c27b3ce99ce8a1316f7df835a7ec731f4367fbf2798b9d6` |

## Reproduction and inventory

Run from backend in the existing environment with the isolated migrated copy and installed mobile tooling. Use a separate output directory. The warning report is deterministic for the snapshot. Timings vary.

```shell
python scripts/review_warnings.py ../outputs/phase2c1/catalogue.db ../outputs/phase2c3/replay
python scripts/verify_review.py ../outputs/phase2c1/catalogue.db ../outputs/phase2c3/replay
python -m uvicorn declaration_server:app --app-dir tests/fixtures --host 127.0.0.1 --port 8016
```

The last command is only for synthetic UI checks with a free loopback port. Use the normal API on a separate disposable database for actual catalogue examples.

| Files | Changes |
| --- | --- |
| backend/app/main.py | Single-product opt-in route. |
| backend/app/dietary_shadow.py | Shared assessment of supplied observations while preserving the original entry point. |
| backend/app/declaration_review.py | Safe projection, bounds and policy 0.1.1. |
| backend/tests/test_declaration_review.py | API, privacy, recovery and preservation tests. |
| backend/tests/fixtures/declaration_server.py | Synthetic manufacturer, legacy and malformed emulator fixtures. |
| backend/scripts/assess_declarations.py | Optional complete mobile alert and decoder comparison. |
| backend/scripts/review_warnings.py | Register, paired status changes, groups and diagnostics. |
| backend/scripts/verify_review.py | Paired API replay, mobile decoding, alert equality, examples and timings. |
| mobile/package.json | Registers declarations.test.ts only. No dependency or lockfile change. |
| mobile/src/config.ts | Development-only gate. |
| mobile/src/api/client.ts and types.ts | Single-product parameter and optional untrusted wire field. |
| mobile/src/api/declarations.ts and declarations.test.ts | Typed decoder, display rules, local order, privacy and compatibility checks. |
| mobile/src/components/DeclarationCard.tsx | Expandable tabs, evidence, uncertainty and controls. |
| mobile/src/screens/ResultScreen.tsx | Places review after public alerts and allows alternative titles to grow. |
| docs/phase-2c3-warnings.jsonl and phase-2c3-diagnostics.json | Complete paired register and grouped findings. |
| docs/phase-2c3-examples.json and phase-2c3-verification.json | Eight actual HTTP results and verification measurements. |
| docs/phase-2c3-review.md and docs/phase-2c3-screens/ | This report and all 21 named captures above. |

## Activation prerequisites

Keep pilot-1 in shadow mode and scoring at 0.2.1-draft. Before separately authorizing 2B.4, review the six raw reason defects (one missing sugar and five missing saturated fat), verify supported high warnings and older clients, rerun full score/rank and eligibility comparisons and prepare rollback. Do not tie eligibility activation to dietary review activation. The latter needs individual warning adjudication, broader multilingual and malformed-label coverage, source and derivative review, independent validation of any absence wording, payload budgets, physical hardware, spoken TalkBack and release testing. Keep profile selection on device. No Phase 2B.4 work was started.
