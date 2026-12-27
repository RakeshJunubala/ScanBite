# Phase 2C.1 ingredient interpretation review

**Local review only.** The interpreter runs through a Python function or development CLI. No request path calls it. Across 930 products, 642 had at least one unresolved observation and a further 256 lacked ingredient text. These findings rule out using the result as a dietary clearance or as a replacement for scoring inputs.

## Closure and branch

Reviewed the 26-file diff from `ac15fe6` through `be339fe`, `6b11144` and `f84919c`, verified ancestry and a clean tree, and checked the implementation against the [accepted mobile review](phase-2b3-review.md). The adapter supports both evidence schemas and legacy fallback, treats malformed or unsupported data conservatively, distinguishes failed requests from confirmed misses and keeps fictional data in demo mode. The result view qualifies incomplete nutrition, origin, freshness, conflicts and profile uncertainty. Profile matching stays local. The development eligibility display has no enforcement effect.

Reviewed the 13 committed emulator captures and API examples. Visible peanut and vegetarian settings belong to the synthetic test profile. Local development details are visible. No personal profile, credentials, private reviewer notes or accidental database artifacts found. The only package script change registered storage and evidence tests. Lockfile, dependency versions and backend were unchanged. Rechecked the protected hashes, 272 backend tests, 38 mobile tests, Ruff and TypeScript before pushing.

Pushed `feature/phase2b3-mobile-evidence` at `f84919c54f4f969d82eea6be807b89a1646fbcc9`. Both backend and mobile-logic passed in [GitHub Actions run 52106992502](https://github.com/RakeshJunubala/ScanBite/actions/runs/52106992502). Created `feature/phase2c1-ingredient-interpretation` from that exact commit after CI passed. Phase 2C.1 has no remote push or CI claim. No merge or deployment. Physical-device, TalkBack and release-build testing remain pending. Phase 1C stays open.

## Audit of existing behavior

| Path | Behavior and risks |
| --- | --- |
| `backend/app/sources/off.py`, models and repository | Ingredient text with language fallback, external additive tags, labels, allergens and traces are independent inputs. A missing text field does not invalidate the other fields. |
| `backend/app/scoring/ingredients.py` | Splits commas and semicolons outside brackets. Top-three added sugar uses ingredient heads, while any-sugar searches whole items including children. A negative phrase can suppress another positive in that item. Substrings can match sugarcane fibre. Refined flour aliases including maida, palm variants and sweeteners use separate lists. Local exclusions limit hydrogenation matches. No tree, quantity scope or source offsets. |
| `backend/app/scoring/additives.py` | Accepts prefixed and some bare numbers with exclusions. Deduplication loses repeated positions. Spaced suffixes can be missed, unrelated numbers can match, and lookup may fall back to a base code. A default animal flag of no is weak evidence for an unknown code. |
| `backend/app/scoring/engine.py` | Merges text and tag codes. Additive risk and caps, sweetener and drink handling, first refined flour, top-three sugar, palm and hydrogenation feed scoring or reasons. The reason generator also relies on available nutrient values. |
| `backend/app/evidence.py`, `history.py` | Evidence uses existing product and score data, including unresolved identifiers. Scoped events record observations separately from product facts. No shared ingredient grammar. |
| `mobile/src/profile/alerts.ts` | Local word-start matching, lookalike exclusions, aliases, custom terms, separate traces and may-contain text. Eggless exceptions and mayonnaise heuristics can disagree with one another. Prefixes and broad aliases can overmatch, and unexpected separators or wording can hide a declaration. Missing evidence stays uncertain. |
| `mobile/src/api/evidence.ts`, `ResultScreen.tsx` | Validate evidence, qualify unknown additive sources, display raw ingredients and local alerts. The mobile layer repeats normalization, negative exceptions and term matching independently of scoring. |

**Frozen paths.** All existing source files remain unchanged. In particular the legacy tokenizer, additive extraction and table, tag merge, score flags, arithmetic, caps, reasons, ranking, recommendations and public profile logic remain authoritative. Methodology remains `0.2.1-draft` and `pilot-1` stays in shadow mode.

**Open issue before Phase 2B.4 activation.** Correct only the backend reason wording when unavailable nutrients are described as low. Cover the mayonnaise with missing sugar and five records missing saturated fat, retain supported high warnings, compare every numeric field and check older clients. The mobile guard already exists. Raw API reasons remain affected.

## Inventory and development interface

| File | Purpose |
| --- | --- |
| `backend/app/ingredient_vocabulary.py` | Local vocabulary 0.1.0, aliases, role grammar and exact additive table projection. |
| `backend/app/ingredient_interpretation.py` | Typed schema 1.0.0, span-preserving parser and pure interpretation entry point. |
| `backend/scripts/interpret_ingredients.py` | Read-only snapshot inspection, optional event linkage and aggregate comparison. |
| `backend/tests/test_ingredient_interpretation.py` | 47 cases covering lexical, structural, privacy, compatibility and regression boundaries. |
| [phase-2c1-impact.json](phase-2c1-impact.json) | Counts by real and demo product, unresolved reasons and per-comparison barcode lists. |
| `docs/phase-2c1-review.md` | Audit, examples, verification and handoff. |

Local commits `a5289ce` and `75045f6` contain the engine and the inspection/test package respectively. This report follows separately. Run from backend in the existing virtual environment with a disposable snapshot.

```shell
python scripts/interpret_ingredients.py --text "Colour (150 d), E 471. May contain peanuts."
python scripts/interpret_ingredients.py --db ../outputs/phase2c1/catalogue.db --barcode 8901764042911
python scripts/interpret_ingredients.py --db ../outputs/phase2c1/catalogue.db
```

The CLI opens SQLite with mode=ro in a read transaction. The public catalogue restore also works without private history. Only a unique matching active ingredients observation with identical text supplies an event reference. A reference links the declaration as a whole and says nothing about independent verification. Keep single-record output private. Aggregates omit event IDs, notes and raw submissions.

### Contract and rules

- `interpret(text, evidence_reference=None)` takes the reference as a keyword. The Pydantic Interpretation contains schema_version, vocabulary_version, mode (shadow), original_text including null, optional evidence_reference and ordered observations. Null, blank and missing inputs yield no observations.
- Each Observation has zero-based preorder order, nullable parent pointing to an earlier order, start inclusive and end exclusive in Unicode code points, raw slice, normalized name, optional canonical_id, additive_id and additive_status, context, optional processing and quantity, origin, optional origin_basis, rule and unresolved flag. Children can be recovered by parent. Parent spans can overlap children. Named section spans cover the heading only. The full input retains separators and context markers. Consumers using UTF-16 must convert offsets.
- Single-character punctuation translations preserve offsets. Apply NFKC, case folding, whitespace and selected hyphen folding to sliced names. Explicit aliases cover plurals, spellings and local names such as groundnuts, soya, maida and suji. Canonical IDs are local phrase keys. The starting references are the existing scoring dictionaries, mobile alert vocabulary and observed catalogue wording. No external registry identity is asserted.
- Match a complete E or INS token or a code under a recognized additive role. Accept three or four digits, optional a–h and supported Roman qualifiers i–vi. Preserve repetitions. Exact membership in `backend/app/scoring/data/additives.json` determines recognition. Generic codes stay generic. Unknown syntax or missing entries stay unresolved. The engine reads only identifier and animal-origin hints from this draft table. An explicit from soy, sunflower or egg clause supplies source wording. Named botanical phrases can indicate plant origin. Multiple possible and unknown remain distinct. No suitability, scientific assessment or health score follows.
- Balanced parentheses, brackets and braces support nested groups. Commas, semicolons, ampersands, and, newlines and sentence stops split at the current depth. Selected colon headings introduce sections. Malformed tails and nesting beyond the depth limit of 12 remain unresolved. Parenthetical synonyms collapse into one observation.
- Context distinguishes direct, compound, contains, may_contain, cross_contact, negated, dietary_claim, processing_claim and unresolved. Supported headers scope lists. Local free-from modifiers and processing terms are recorded separately. Positive and contradictory observations coexist. A contains clause is wording on a label and does not by itself establish allergen status.
- Quantity preserves raw, value, unit and basis. Supported known names and mixed spices accept parenthesized percentages or g, mg and ml, plus trailing percentages. A top-level ingredient percentage uses product basis. Nested percentages and absolute measures retain unknown basis. Recognized serving and nutrition headers suppress quantity extraction. Multiple or excessive percentages remain unresolved. No totals, order estimates or missing-value defaults.

## Catalogue impact

Read-only pass over a backup of the verified Phase 2B.2 copy, with 922 real and 8 demo products. Of 674 declarations, 666 were real. All 256 missing declarations were real. There were 107 unique exact history links. The [machine-readable report](phase-2c1-impact.json) distinguishes observation counts from affected products. Rows overlap.

| Signal | Observations | Products |
| --- | ---: | ---: |
| All | 10,318 | 674 |
| Unresolved | 5,455 | 642 |
| Recognized additive | 1,034 | 337 |
| Unresolved additive | 360 | 192 |
| Structural compound candidate excluding additive roles | 980 | 425 |
| Explicit quantity | 300 | 222 |
| Unknown quantity basis among these | 35 | 24 |
| Multiple possible origins | 194 | 134 |
| Unknown origin including wrappers and claims | 9,823 | 673 |
| Ambiguous name | 422 | 267 |
| Negated | 2 | 2 |
| Processing wording | 36 | 35 |
| Non-hydrogenated subset | 1 | 1 |
| Dietary wording | 0 | 0 |
| Contains | 543 | 157 |
| May contain | 105 | 39 |
| Cross-contact | 12 | 2 |

Unresolved observations include 3,867 unmatched phrases, 422 ambiguous names, 396 unsupported quantities or bases, 351 codes absent from the exact table, nine code syntax failures, 185 unparsed groups or suffixes, 168 bracket errors, 55 excluded numeric contexts, one uncertain claim and one empty group. Counts are parser output, not measured accuracy. A parent can represent a qualifier or disclaimer. Claims outside ingredient text were outside the pass.

Text-only identifier sets differed on 231 products. 205 had a legacy-only code, 60 had a shadow-only code and 34 had both. The comparison includes syntactically extracted unknown IDs, excludes external tags and collapses duplicates only for comparison. The legacy any-sugar signal appeared alone on 58 products and the shadow signal alone on zero. The comparison uses positive-context canonical terms from the legacy list plus explicit sugar variants. Hydrogenation differed on 13 products. Broader substring matches, malformed text, missing aliases, role requirements and subclass handling all contribute. These differences could affect additive adjustments, drink caps and processing explanations if wired into scoring. No such changes were simulated or activated.

## Manual catalogue checks

Excerpts from the local catalogue, including Open Food Facts records. Offsets refer to the full declaration. Preserve the catalogue's source attribution and licensing when redistributing.

| Barcode and case | Observed result and limitation |
| --- | --- |
| 8906131685029 Slurrp Farm Milky Choco Chip Cookies | Multigrain flour blend at [9,58) has 43% under Cookies with unknown basis and whole wheat and jowar children. Non-hydrogenated edible oil at [348,375) remains distinct under white chocolate chips. |
| 8901764042911 Thums Up | Colour (150 d) yields 150d at [100,105), missed by legacy extraction. 338 and 960 also resolve. Caffeine 8.1 mg/100 g stays outside ingredient quantities. A flavour suffix is unresolved. |
| 8901058000269 MAGGI noodles | Refined wheat flour (Maida) is one identity. Thickeners 508 and 412 resolve. 501(i), 500(i) and 451(i) retain their qualifiers and remain unresolved. |
| 8901030872693 mayonnaise | E 1442, E 1450 and E 202 resolve. E 385 remains unresolved. Soya at [283,287) stays may_contain. Vitamin A & D splits too broadly and packaging metadata produces noise. |
| 8886467122392 Pringles Original | Dried Potato (48%) is top-level. INS 471 at [85,92) under emulsifier has multiple possible origins. |
| 8906009070834 Unibic | INS 322 from Soy at [183,199) has explicit plant wording. INS 471 remains ambiguous. INS 503 ii remains unresolved. |
| 8906036300027 peanut chikki | Contains peanut and the facility list are separate. Peanuts at [239,246) is cross-contact. |
| 8906009532356 | No Added Sugar at [155,169) is a local claim. Other sugar wording survives. Unbalanced groups limit interpretation. |
| 8901030902369 and 19017648 | Broken brackets and a missing separator near caffeine respectively prevent complete matching. |
| 8901063338593 bread | Missing text yields no observations or inferred absence. |

No sugarcane fibre or fiber declaration was found, including spaced sugar cane variants. Cane sugar is a different term.

### Synthetic fixtures only

- Sugar-cane fiber, cocoa butter, coconut milk and eggplant yield no sugar, dairy butter, milk or egg identity. Natural flavors remains ambiguous.
- Eggless mayonnaise followed by Contains egg preserves the negation, mayonnaise and positive declaration. May contain peanuts and a facility handling nuts stay separate. Lactose-free milk retains milk. Dairy-free, sugar-free and no added sugar are claims.
- Chocolate chips (8%) (sugar 12%, cocoa solids, cocoa butter, emulsifier (INS 322)) gives parents [null, 0, 0, 0, 0, 4]. Only 8% has product basis.
- INS 150d, INS150D, E150d and Colour (150 d) converge. INS 150 remains 150. Emulsifier (471) and E 471 preserve separate occurrences. Lot 471 produces no additive.
- Non-hydrogenated, hydrogenated and partially hydrogenated oils have separate processing values. Whole wheat flour (45%), cocoa powder 5%, fruit content 20% and milk solids (10%) retain their literal quantities. Unknown amounts remain null.

## Verification and preservation

| Check | Result |
| --- | --- |
| Backend pytest with isolated legacy copy configured | 319 passed. One existing Starlette TestClient httpx deprecation warning. |
| Ruff check app tests scripts and formatting of four new Python files | Passed |
| Mobile test:logic and typecheck | 38 passed, zero skipped. TypeScript exit 0. |
| SQLite integrity_check and foreign_key_check | Both legacy baseline and analysis copy returned ok and zero violations. |
| Row comparisons | All 930 products and 127 submissions equal the isolated baseline. All 666 events equal the verified history copy. |
| Public catalogue restore | Repeated deterministic report matches except private reference counts. Source bytes unchanged. All spans and parent ordering checked. |
| Existing product, score and rank digest | All 930 matched SHA-256 `0be87c0877ad6e785e9202ff114dfc28188501f63daceee505e899822bef4217`. Numerical ratings and ranks unchanged. |
| Eligibility | All 142 Phase 2B.1 impact cells matched. |
| Git whitespace checks | Passed for staged changes. |

Protected SHA-256 values matched the pre-work baseline. No maintained migration, catalogue rewrite, dependency change, external AI call or Phase 1C environment change.

| File | SHA-256 |
| --- | --- |
| backend/data/products.db | `1928f355d06c000a2b9a5640af0eaa55aed7acd50c894655ef69de43cd6640de` |
| backend/data/catalogue.json | `81c50620b2e9c679f35659f4d6d1afbd339a3597f30265be1c16deb3ad9cc02b` |
| Phase 1C products.smoke.db | `63cdc3685e046e0d407abe914b9f9fe8c94c4322a3810127221e1ed35a198b10` |
| Phase 1C smoke-test-report.json | `1e10b91a095b7a282c27b3ce99ce8a1316f7df835a7ec731f4367fbf2798b9d6` |

## Handoff

**Phase 2C.2** should consume versioned observations alongside scoped label, allergen and trace evidence in shadow mode. Validate versions, retain conflicts, distinguish direct, precautionary and facility language, and keep profile evaluation local. Missing text, ambiguous origin, unsupported languages and unrecognized claims must never produce an all-clear. Build a manually reviewed corpus covering list scope, qualifiers, incomplete brackets, mixed nutrition panels, aliases and regional spelling before considering activation. Measure missed positives and false alerts separately. Phase 2C.3 can later expose reviewed spans and uncertainty.

**SIID** should map these local keys to reviewed stable identifiers with versioned references, family relationships, source-specific origin and independent scientific review. Preserve unknowns and the original wording across revisions. **SRM** should evaluate any proposed signal in a separately approved methodology version with explicit quantity basis, duplicate and uncertainty rules, signed-off fixtures and full score, verdict and rank comparisons. No automatic transfer from a lexical match to a penalty.
