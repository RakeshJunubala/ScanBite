# Phase 2C.2 dietary and allergen intelligence

**Local review only.** The engine evaluates product declarations independently of scores. No API, mobile or stored profile changes. The strongest reason to keep this in shadow mode is the 5,035 unresolved observations, including 360 unresolved additive references. A second reason is the number of existing warnings that become unknown under stricter matching.

## Closure and scope

Reviewed the six additions from `f84919c` through `dfc152cb4cd8412d1f0228b8119d2f5826ea6d35`. Confirmed clean ancestry, bounded aliases, exact subclass lookup, Unicode source slices, parent ordering, explicit quantities and shadow-only integration. The committed impact report contains aggregates and barcodes. The review contains catalogue excerpts and synthetic examples. No private evidence identifiers, personal profiles or unintended binaries found. All scoring-critical files were unchanged. Rechecked 319 backend tests, 38 mobile tests, Ruff, TypeScript, preservation and hashes.

Pushed only `feature/phase2c1-ingredient-interpretation` and confirmed the exact remote SHA. Both backend and mobile-logic passed [GitHub Actions run 52109085608](https://github.com/RakeshJunubala/ScanBite/actions/runs/52109085608). Created `feature/phase2c2-dietary-allergen-intelligence` at that SHA after both jobs succeeded. No 2C.2 push, merge or deployment.

## Existing behavior audit

- Backend OFF ingestion maps ingredient text, labels, allergens, traces and additive tags independently. Product status describes the record. Evidence projects reported tags and a vegetarian claim. History can attribute specific scopes. The backend does not decide personal profile compatibility.
- The scoring table carries yes, maybe and no animal flags, including a default for unknown identifiers. Scoring merges tag and text codes and can fall back to a base code. Neither that fallback nor the risk classification establishes the source used by a manufacturer.
- Mobile `src/profile/alerts.ts` merges evidence and product declarations. A tag or word-start match before “may contain” warns. Trace tags and subsequent text prompt caution. Otherwise the result is unknown. Generic nuts and tree nut traces can trigger peanut caution. Milk terms can trigger lactose warnings. Facility language can become direct presence. Prefixes can match unrelated names or address text. Unusual separators, OCR errors, languages and missing tags can hide real declarations.
- Existing diets warn for meat/fish and usually egg. Eggetarian permits egg. Vegan adds dairy and honey. Jain adds selected roots and honey and cautions on ginger. Mayonnaise is an egg proxy even after removing eggless wording. The diet search can include trace wording. Animal flags have a shellac exception outside vegan. Unknown additive sources prompt caution. Missing lists return unknown. A vegetarian label changes explanatory copy without establishing compatibility.
- Profile storage and selection remain on the phone. Matching, plant-lookalike exceptions, additive normalization and negation are duplicated across mobile, legacy scoring and the interpreter. This phase measures those differences without switching consumers.

## Architecture and file inventory

| Addition | Purpose |
| --- | --- |
| [declaration_terms.py](../backend/app/declaration_terms.py) | Exact overlay 0.2.0 over the original 0.1.0 vocabulary, named ingredient groups and alias reuse. |
| [dietary_shadow.py](../backend/app/dietary_shadow.py) | Pure all-category assessment, source attribution, policy, conflict and uncertainty logic. |
| [declaration_audit.py](../backend/scripts/declaration_audit.py) | Frequency analysis, source-span comparison with existing additive extraction and status transitions. |
| [assess_declarations.py](../backend/scripts/assess_declarations.py) | Read-only CLI, isolated service lookup and local execution of the actual mobile function. |
| [test_dietary_shadow.py](../backend/tests/test_dietary_shadow.py) | Reviewed validation dataset with reasons, catalogue checks, evidence verification and privacy tests. |
| [phase-2c2-gaps.jsonl](phase-2c2-gaps.jsonl) | All 2,385 distinct normalized gaps with example, span, frequency, product count, causes, relevance, origin review and remaining count. |
| [phase-2c2-discrepancies.jsonl](phase-2c2-discrepancies.jsonl) | All 231 affected barcodes with original declarations, match sets, changes, category, rule, offsets, review state and implications. |
| [phase-2c2-impact.json](phase-2c2-impact.json) | Coverage, category counts, all diet and allergen totals and mobile transitions by group. |
| This review | Verification, limitations, references and handoff. |

Local implementation commits are `3871f2c`, `b81be1c` and `9edd51c`, followed by the review commit. All nine files are additions. The JSONL reports reproduce text from the existing catalogue, including occasional commercial contact and licensing text captured alongside ingredients. Preserve original catalogue attribution including [Open Food Facts database terms](https://world.openfoodfacts.org/terms-of-use) when redistributing. No private submission data is needed to reproduce the gap and discrepancy files.

Run from backend with the existing environment and an isolated copy. Report generation also uses the installed mobile Node dependencies.

```shell
python scripts/assess_declarations.py --db ../outputs/phase2c1/catalogue.db --barcode 8904071700024
python scripts/assess_declarations.py --db ../outputs/phase2c1/catalogue.db --report-dir ../outputs/phase2c2
```

The assessment envelope is schema **1.0.0**, policy **declarations-0.1.0**, mode **shadow**. Ingredient schema remains 1.0.0. `assess(product, history)` returns every category. No health profile argument, network service, storage or external inference is involved. Per-category indices reference signals, which carry kind, identity, raw wording, origin and scope. Their observation links lead to the original half-open Unicode spans and parent chain. Tag-only signals have no invented offsets. Claims, evidence gaps and conflicting indices remain visible.

Provenance joins by scope. Active matching observations identify the mapped source and verification separately, including packaging reviews of other sources. A manufacturer claim alone remains unverified. Off-source tags, community records, demo records and unattributed values remain distinguishable. Differing active payloads retain references and block favorable conclusions. Alternative historical payloads are not merged into the current declaration. Single-record CLI output may include opaque local event references and must stay private. A future public projection must remove these.

## Policy and precedence

Diet definitions apply only to listed ingredients. They make no assertion about manufacturing aids, certifications or shared equipment.

| Diet | Working definition |
| --- | --- |
| Vegetarian | Excludes explicitly named meat, fish, listed animal derivatives and egg. Permits dairy and honey. |
| Vegan | Also excludes named dairy and honey. Isolated lactose without further evidence leaves origin open. |
| Eggetarian | Uses the listed meat and fish exclusions and permits eggs and dairy. |
| Jain | Uses vegetarian exclusions plus selected roots, onion, garlic and honey. Ginger yields unknown without stronger exclusions. |

These are limited comparison policies. Egg derivatives, dairy, honey, roots, ginger preparation and trace preferences need configurable treatment. The exact sets are in the vocabulary file. Excluded direct or contains evidence takes precedence over source claims. Matching claims and contrary evidence are both returned. An unsupported role, origin, disputed source, missing list or unresolved term can leave the result unknown. Compatible requires an evaluable list within the bounded vocabulary and no blocking signal. A vegetarian mark is never required. Cross-contact cannot independently establish incompatibility.

The taxonomy separates peanut, tree nuts, wheat, gluten cereals, milk protein source, lactose, soy, egg and sesame. The [FDA allergen overview](https://www.fda.gov/food/food-labeling-nutrition/food-allergies) distinguishes peanut, tree nuts and wheat. The broader cereal group includes wheat, barley and rye as described by [NIDDK](https://www.niddk.nih.gov/health-information/digestive-diseases/celiac-disease/definition-facts). [NIDDK's lactose overview](https://www.niddk.nih.gov/health-information/digestive-diseases/lactose-intolerance/definition-facts) distinguishes lactose intolerance from milk allergy. These references inform vocabulary boundaries only. No regulatory compliance determination was made.

1. Direct or nested named ingredients and positive reported declarations yield contains. The response separates direct and declared evidence. This means a named source is reported, without measuring protein, dose or clinical risk. Named oils and derivatives require additional review before consumer use.
2. Trace or facility evidence alone yields may_contain. Both remain visible alongside any stronger positive. The facility rule handles selected handling and processing lists through a sentence boundary.
3. Negative claims never prove absence. Contradictory positives stay visible with the claim. Unknown origin, malformed text, unrecognized declarations and missing lists block unsupported absence statements.
4. None_declared requires usable ingredients, a recognized explicit declaration, no relevant match and no blocking uncertainty. It only describes the available wording. Unknown covers insufficient information. No outcome certifies safety.

Generic nuts are ambiguous. Wheat-free does not negate barley. Milk wording leaves lactose unresolved. Explicit soy origin can support a named soy source. Codes alone cannot establish suitability. The lists are English-focused and incomplete. Indian labelling review, mixed scripts, ingredient exemptions, processing, fish, crustaceans, sulphites, additional allergen groups and jurisdiction-specific thresholds need independent review.

## Vocabulary and additive review

The same 930 records supplied 674 lists and 10,318 observations in both passes. Only whole, unambiguous names on unmatched observations were resolved. Original spans, order, existing aliases and additive behavior are unchanged.

| Measure | 2C.1 | 2C.2 |
| --- | ---: | ---: |
| Unresolved occurrences | 5,455 | 5,035 |
| Distinct unresolved terms | 2,385 | 2,334 |
| Products affected | 642 | 620 |
| Recognized additive occurrences | 1,034 | 1,034 |
| Unresolved additive occurrences | 360 | 360 |
| Products with differing additive sets | 231 | 231 |

Of the initial occurrences, 3,660 lacked identity, 878 suggested boundary or syntax issues, 436 were exact-name candidates, 121 suggested spelling variants, 351 lacked an exact additive entry and nine had unsupported code syntax. The overlay resolved 420 occurrences. Grouped or modified names without an exact raw match remain open. Origin is tracked separately. Frequency and relevance are review priorities, never evidence of identity.

Nature identical flavouring substances occurred 88 times across 88 products, flavour 79 across 78 and spices 79 across 79. Keep generic blends open. Lodised salt occurred 59 times across 56 products and may reflect OCR. No silent repair. 500(ii) and 503(ii) occurred 57 and 41 times. Never assign a subclass from a family. Reviewed additions include hydrolysed groundnut protein, soy protein crisps, sesame seed, tree nuts, whey powder, onion and garlic variants.

The register reproduces the exact 2C.1 barcode list. Existing and shadow matches compare text only. The 205 legacy-only and 60 shadow-only groups overlap on 34 products. Categories below are candidate explanations and can overlap. All cases remain open pending adjudication.

| Category | Products | Manually inspected example |
| --- | ---: | --- |
| Bare number or unrecognized role | 89 | 19010588 has Humectant 420(ii) without a wrapper or prefix. Legacy may have useful evidence. |
| Malformed group | 89 | 19017198 has mismatched brackets around E 223. Legacy recognizes a token in a broken declaration. |
| Suffix or subclass | 13 | 19017648 has Colour (150 d), captured as 150d. The same record loses 338 near merged wording. |
| Embedded prefix | 40 | 2000000000015 has INS 322 (soy). The suffix blocks a clean match and may carry important origin wording. |
| Role or normalized identifier | 50 | 7622202030819 has Emulsifiers (442, 476). A role supports extracting 442 even without an exact table entry. |

Retain both interpretations for review. A changed code can affect source checks, existing tag merge, fallback, adjustments or caps. No change to scoring or hazard judgments follows.

## Catalogue impact

The CLI evaluated every product on the isolated migrated snapshot. It executed the installed mobile profileAlerts function locally against the same service results with every supported option and no personal settings. Diet warn maps to incompatible, caution and unknown to unknown. Allergen warn maps to contains, caution to may_contain and unknown to unknown. The impact JSON retains original transitions. Differences measure changes of category without assuming either system is ground truth.

### Real products (922)

| Diet | Compatible | Incompatible | Unknown | Conflict | Missing list | Origin gap | Different |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Vegetarian | 43 | 6 | 873 | 0 | 256 | 487 | 46 |
| Vegan | 28 | 236 | 658 | 1 | 256 | 487 | 68 |
| Eggetarian | 43 | 3 | 876 | 0 | 256 | 487 | 46 |
| Jain | 35 | 144 | 743 | 0 | 256 | 487 | 68 |

| Allergen | Contains | May contain | None declared | Unknown | Conflict | Different |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Peanut | 64 | 13 | 11 | 834 | 0 | 50 |
| Tree nuts | 64 | 43 | 13 | 802 | 0 | 26 |
| Wheat | 167 | 23 | 12 | 720 | 0 | New |
| Gluten cereals | 204 | 31 | 11 | 676 | 0 | 22 |
| Milk protein source | 221 | 43 | 3 | 655 | 0 | New |
| Lactose | 2 | 0 | 3 | 917 | 0 | 282 |
| Soy | 151 | 37 | 13 | 721 | 0 | 29 |
| Egg | 3 | 1 | 13 | 905 | 0 | 13 |
| Sesame | 38 | 11 | 13 | 860 | 0 | 17 |

### Demo products (8)

| Diet | Compatible | Incompatible | Unknown | Conflict | Missing list | Origin gap | Different |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Vegetarian | 0 | 0 | 8 | 0 | 0 | 6 | 0 |
| Vegan | 0 | 2 | 6 | 0 | 0 | 6 | 0 |
| Eggetarian | 0 | 0 | 8 | 0 | 0 | 6 | 0 |
| Jain | 0 | 2 | 6 | 0 | 0 | 6 | 0 |

| Allergen | Contains | May contain | None declared | Unknown | Conflict | Different |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Peanut | 0 | 0 | 0 | 8 | 0 | 1 |
| Tree nuts | 0 | 0 | 0 | 8 | 0 | 1 |
| Wheat | 3 | 1 | 0 | 4 | 0 | New |
| Gluten cereals | 3 | 1 | 0 | 4 | 0 | 0 |
| Milk protein source | 2 | 0 | 0 | 6 | 0 | New |
| Lactose | 0 | 0 | 0 | 8 | 0 | 2 |
| Soy | 1 | 0 | 0 | 7 | 0 | 0 |
| Egg | 0 | 0 | 0 | 8 | 0 | 0 |
| Sesame | 1 | 0 | 0 | 7 | 0 | 0 |

Origin counts include additive tags without source attribution and overlap definitive exclusions. Zero detected allergen conflicts cannot establish that no conflicts exist. Among real products 237 lactose warnings became unknown because milk wording alone cannot establish lactose content. For peanut, 35 cautions became unknown, including nonspecific nut traces. Two warnings became unknown on difficult text. Review every warning downgrade before integration. Some misses reflect damaged groups or missing separators. Generic malt extract lacks a specified cereal. This phase cannot estimate sensitivity or specificity.

## Validation and actual examples

The fixture tables record expected outcomes and reasons. **14 actual and 30 synthetic fixtures passed** independently of the catalogue coverage measures. Six additional tests cover source verification, missing information, conflicting dimensions, scope, public API privacy and catalogue regression. The fixtures are manually reviewed policy examples, not an independent clinical or regulatory validation set.

- 8904335604150 has both a vegan tag and Honey. The vegan result is incompatible with a preserved conflict. 8901262150088 reports milk and leaves lactose unknown.
- 8904071700024 lists peanut, wheat, milk and sesame in factory wording. Separate positive tags for milk and sesame coexist with the facility evidence. Peanut and wheat remain possible exposure.
- 8901058000269 MAGGI reports wheat and a milk trace. 8906131685029 Slurrp Farm reports wheat and milk and a tree nut trace. 8901030872693 mayonnaise has both reported soy and soy precaution. Egg remains unknown.
- 8901058851298 and 8901058000252 name peanut or groundnut protein. 8886467122392 Pringles contains INS 471 with unresolved origin. 8901063338593 bread remains unknown despite its product name.
- Synthetic cases cover eggless mayonnaise with egg powder, vegan milk solids, dairy-free milk, no added sugar, sugarcane fibre, plant milk and cocoa butter, malformed groups, facility lists, nested traces and disjoint wheat, gluten, peanut, tree nut, milk and lactose evidence. Missing lists with unrelated tags cannot produce an all-clear.

## Verification

- Full backend pytest with isolated legacy copy configured passed 369 tests with one existing Starlette httpx deprecation warning. All 38 mobile logic tests passed. TypeScript, Ruff lint, formatting of new Python files and Git whitespace checks passed.
- Repeated generation produced byte-identical reports. The public catalogue restore reproduces term rows, discrepancy rows, outcomes and spans. All 930 product rows and 127 submission rows matched the legacy baseline. All 666 events matched the isolated verified copy. Both comparison databases passed integrity_check and foreign_key_check.
- All 142 eligibility impact cells matched. The full product, score and rank SHA-256 remained `0be87c0877ad6e785e9202ff114dfc28188501f63daceee505e899822bef4217`. No numerical rating or rank changed. Existing methodology 0.2.1-draft, pilot-1 shadow behavior, flags, recommendations, alerts, dependencies and storage remain unchanged.
- No maintained migration or rewrite. All four SHA-256 values matched before and after.

| Protected file | SHA-256 |
| --- | --- |
| backend/data/products.db | `1928f355d06c000a2b9a5640af0eaa55aed7acd50c894655ef69de43cd6640de` |
| backend/data/catalogue.json | `81c50620b2e9c679f35659f4d6d1afbd339a3597f30265be1c16deb3ad9cc02b` |
| Phase 1C products.smoke.db | `63cdc3685e046e0d407abe914b9f9fe8c94c4322a3810127221e1ed35a198b10` |
| Phase 1C smoke-test-report.json | `1e10b91a095b7a282c27b3ce99ce8a1316f7df835a7ec731f4367fbf2798b9d6` |

## Handoff

Phase 2C.3 should begin with a redacted, opt-in development view. Validate model versions and legacy fallback. Show exact wording and source, separate direct and precautionary signals, preserve conflicts, explain unknowns and keep all personalization on device. Test accessibility and stale requests. Require manual review of warning downgrades, scope inheritance, ambiguous flavour qualifiers, OCR, multilingual text and missing declarations before any proposed replacement. Phase 1C remains open. Physical-device, TalkBack and release checks remain pending. Preserve the six raw backend reason corrections for the separate pre-2B.4 compatibility change.

SIID should curate reviewed aliases, multilingual identity, family versus subclass, derivative and origin evidence with citations, scope and revocation. SRM needs independent scientific assessment, explicit quantity bases, tag reconciliation, uncertainty rules and versioned score/rank impact review. Personal preferences and lexical matches must never silently change nutritional ratings.
