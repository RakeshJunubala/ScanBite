# Phase 2B.4A activation readiness

Engineering review, 30 December 2026. No production activation is approved. The reviewed Phase 2C.3 branch was clean at `30bb29c4da9227ffb9cdd1bbb9ba9d2ea557d53d`, descended from `db43ffb`. Reviewed the 42-file diff including 21 screened captures, examples, synthetic fixtures and reports. No profile data or credentials were identified in those deliverables. Commercial label OCR includes printed contact information. Only test registration changed in the mobile manifest. Dependencies and lockfiles stayed fixed. The original review required an explicit development setting outside demo. Pushed only `feature/phase2c3-mobile-ingredient-intelligence`, verified the remote SHA and [Actions run 52711848740](https://github.com/RakeshJunubala/ScanBite/actions/runs/52711848740) with backend and mobile-logic successful before branching.

Local branch `feature/phase2b4a-activation-readiness` starts at that exact commit. Phase 1C remains open. No merge, deployment, maintained migration, catalogue rewrite or Phase 2D implementation.

## Decisions

| Decision | Production | Next gate |
|---|---|---|
| Rating eligibility | **No-go**. Go for controlled engineering preview. | Approve suppression contract and cache retirement across clients, assess lost comparisons, validate comprehension and accessibility on devices. |
| Dietary classifications | **No-go** | Resolve source conflicts, uncertain origins, compound rules and diet definitions with independent review. Keep claims separate. |
| Allergen and intolerance classifications | **No-go** | Adjudicate remaining direct differences against original packs, separate contact from presence and lactose from milk protein, independently validate recall before any replacement. |
| Warning corrections | **Hold for separate approval** | Review five proposed changes and harmonize additive extraction separately. Preserve current alerts throughout. |

## Explanation audit

The fallback in `backend/app/scoring/engine.py` could report all three nutrients as low when no measured high, positive or moderate fact took precedence. Missing facts are omitted by the fact builder. The fallback now requires complete core data. Partial reasons keep supported text, including measured highs, drink and processing warnings, with a qualifier. Missing-table reasons already list gaps or insufficient data. The mobile evidence adapter already qualifies old reasons and checks measurements. Search, alternatives and history use scores or the same product projection. Bundled demo wording remains unchanged.

[All 88 changed explanations](phase-2b4a-explanations.json) include old and new text, missing keys and rationale. Of 930, 842 unchanged, 82 qualified, six corrected and qualified. Sugar was missing for 8901030872693. Saturated fat was missing for 3948764061257, 4897036692455, 8902579203016, 8903754000086 and 8906006720114. Missing sodium and energy are covered by fixtures. A measured zero remains usable. Mayonnaise still scores 92 Great by default. No altered weights, caps, thresholds, ranking or stored values under 0.2.1-draft.

## Independent controls and rollback

Each mobile switch requires a real backend URL, demo off, development runtime and exact value. Missing, malformed or release configuration disables the corresponding preview. No setting is persisted in source or in the profile. Remove the relevant variable and restart Metro with a fresh bundle to roll back. No database action is required.

| Expo public variable | Exact value | Effect |
|---|---|---|
| EXPO_PUBLIC_RATING_REVIEW | pilot-1 | Only a supported, internally consistent eligible result can show a final rating. Suppress list and history score pills, comparative ranks and alternatives during preview. |
| EXPO_PUBLIC_DIET_REVIEW | declarations-0.1.2 | Enable the Diets tab with separate tag, text, origin, provenance and conflict evidence. |
| EXPO_PUBLIC_ALLERGEN_REVIEW | declarations-0.1.2 | Enable the Allergens tab including intolerance and precaution evidence. |
| EXPO_PUBLIC_WARNING_REVIEW | metadata-1 | Explain packaging matches using a fixed local comparison. Keep actual profile alerts visible. |
| EXPO_PUBLIC_DECLARATION_REVIEW | true | Original ingredient review alone. No implicit diet or allergen activation. |

Either classification flag requests the same whole-product opt-in projection using `?review=true&policy=declarations-0.1.2`. No user selections travel in the query or body. Only enabled tabs are displayed. The API remains a publicly callable optional shadow projection, without authorization to use it for decisions. The old opt-in query still returns 0.1.1. Unknown policies return the normal object. The decoder recognizes 0.1.0 through 0.1.2 and classification previews reject mismatched versions. Removing all flags restores normal requests and presentation. No server activation path was added.

The rating preview reuses evidence 1.0.0 and 1.1.0, names missing core facts, explains missing ingredients and withholds on unknown or inconsistent input. No invented verdict or numerical placeholder. Original facts and measured high warnings remain visible. Display facts round to one decimal, so the preview checks against the corresponding measurement within half a display unit. All 861 high negative facts were retained in the catalogue check. The verification limitation is independent of eligibility and record status.

### Older clients and eventual enforcement

V1 callers may ignore shadow fields, use the nested number directly, display a local history copy and request rankings independently. The existing contract requires a score object even when its number is null. The current ring, pill, scale and history support a nullable number and an unknown verdict. Omitting the object or introducing an unrecognized verdict risks a crash. The old missing-rating state cannot distinguish a withheld composite from unavailable data. No historical binaries were exercised.

Before approval, design a versioned V2 response with explicit presentation state, policy version, reason and nullable public rating. Keep internal numbers server-side. Apply the same projection to lookup, search, alternatives, ranks, deltas and any exports. Reject unsupported policies conservatively. A versioned endpoint alone leaves V1 as a bypass. At cutover redact V1 server-side with the existing object, null number, unknown verdict, neutral reason, no reconstructable numerical breakdown, rank or better-choice comparison. Contract-test each supported binary. Retire unsafe routes or require a compatible upgrade if that fails. Invalidate cached ratings by policy epoch and expire offline history before cutover. Already distributed offline copies cannot be revoked by the API alone. A minimum version reduces ambiguity but can strand offline users. No minimum or redaction is enforced here. Future rollback should restore the last approved server projection and invalidate caches together.

## Warning evidence

[Impact and exact before/after alerts](phase-2b4a-impact.json) use zero-based half-open source offsets. For 8904132975408, Til at the beginning of TILAK MARG in the marketed-by address triggered sesame. The address phrase spans [246,256). For 8901192001207, the customer-service telephone area code [666,669) produced additive 120 and four carmine warnings for vegetarian, eggetarian, Jain and vegan. The simulation removes only the specific street context and a narrowly matched phone number. An independent number, ingredient name or additive tag protects the additive hit. Positive fixtures cover sesame, til, carmine and INS 120. The five simulated warnings become unknown, never a safety assurance. The live additive row and all live alerts remain unchanged, including the known erroneous matches. Named-only carmine fixtures are synthetic. No catalogue text used carmine or cochineal by name.

[Individual records for all 17](phase-2b4a-cases.json) retain the supplied product names, OCR including packaging, structured fields, legacy alert, previous finding, exact excerpts and spans, rationale, remaining uncertainty and engineering disposition. Independent packaging evidence is unavailable. Presence here means a source declaration only.

| Barcode | Category | Review of the original wording | New shadow result |
|---|---|---|---|
| 8901030980053 | Peanut | Roasted peanuts 91% after marketing text | Contains |
| 8901063016873 | Gluten | Refined wheat flour before stray bracket | Contains |
| 8901063092853 | Tree nut | CASHEW BUTS needs pack check | Unknown |
| 8901192001207 | Gluten | QR instructions interrupt facility language | Unknown |
| 8901499009708 | Soy | Explicit contains line inside damaged group | Contains |
| 8901719134937 | Soy | SOY LETHIN needs pack check | Unknown |
| 8901725012953 | Gluten | Named wheat flour before merged oil text | Contains |
| 8901725016234 | Gluten | MAIDA REFINED WHEN FLOUR has damaged grain text | Unknown |
| 8901725018016 | Soy | Deflated Soya unresolved | Unknown |
| 8904071704527 | Peanut | Factory handles peanuts | May contain |
| 8904327600405 | Soy | Allergen header names soya before product title | Contains |
| 8906006783058 | Gluten | Plant also processes wheat | May contain |
| 8906010501570 | Soy | Seasoning protein explicitly names soya | Contains |
| 8908005144014 | Tree nut | Almonds 12% adjacent to honey | Contains |
| 8908005144632 | Soy | Soy Lecithi truncated inside blend | Unknown |
| 8996001312506 | Gluten | Wheat flour explicit despite missing separator | Contains |
| 8996001312506 | Soy | Soy lecithin named beside E322(i) | Contains |

Nine direct recoveries, two precautions and six unknowns. The latter eight still count as potential downgrades. No extrapolation from an additive number or a malformed grain name. Policy 0.1.2 appends guarded source spans using existing vocabulary 0.2.0 identities. Original damaged observations and historical baselines remain available. Rules are deliberately narrow and do not model arbitrary multilingual negatives or OCR.

[Additional 84 rows](phase-2b4a-additional.json) reference original text by barcode and category in [the unchanged register](phase-2c3-warnings.jsonl). All 28 parser/boundary differences remain, including weaker shared-facility indications and malt uncertainty. Four of six vocabulary gaps recovered from named soy blends. Two botanical aliases await review. Five of 50 unresolved rows now retain explicit precaution scope. Remaining groups include generic nuts tags, compound dietary wording, animal origin and local practice. No exhaustive adjudication.

[Remaining register](phase-2b4a-warnings.jsonl) compares unchanged public warnings with the new shadow status. Real-product differences fell from 1,399 across 445 to 1,381 across 444. Direct warnings fell from 271 to 258, comprising lactose 235, gluten 7, tree nuts 6, soy 4, sesame 3 and peanut 3. These counts describe possible losses, not validated error rates. Twenty-four status cells changed, including separate wheat and gluten findings. Demo has 10 differences across three products, two direct. No default public alerts changed.

## Claims, ratings and comparisons

[All 930 product rows](phase-2b4a-products.jsonl) contain the old and new shadow status maps, rating projections, category comparisons and unknown-with-claim coverage. Source tuples give source, verification, record match, review source and dispute flag. Exactly 300 real products had matching community claims despite unknown compatibility. All 300 were unreviewed. The overlapping counts were 300 vegetarian, 300 eggetarian and two vegan. Eight demo products were counted separately. The preview distinguishes manufacturer, community and packaging provenance, and only labels checked packaging when verified, matching and undisputed. No manufacturer or reviewed packaging claims were inferred for these 300. Yoga Bar 8904335604150 shows a community vegetarian claim with unknown compatibility and a vegan claim conflicting with honey. Manufacturer and reviewed packaging claim labels were tested using fixtures.

| Real-product metric | Current | Simulated |
|---|---:|---:|
| Public numerical ratings | 735 | 532 |
| Rated anchors with a higher candidate | 586 | 416 |
| Higher candidate pairs before limiting | 29,468 | 15,987 |
| Category ranks | 583 | 425 |

Of 922 real products, 532 eligible, 115 provisional, 88 partial and 187 unknown reproduce pilot-1. Withhold 203 existing ratings. Of the 532 eligible, 116 lack a higher eligible alternative, including seven that lose their last option. Another 390 real products lack an eligible anchor. Among retained ranks 343 percentages change. No eligible anchor loses a rank through the minimum-size threshold. Demo retains eight ratings, four pairs, three anchors with candidates and zero ranks.

For eventual approval filter both anchor and peers by eligibility before applying limits. Keep real and demo separate. Use the same category and strict higher score for candidates. For rank require eight scored members, exclude self and count strictly lower peers divided by all other eligible members. Hide comparisons when the pool is insufficient. The audit checks every legacy rank against actual results. This is a count simulation without a new sorting algorithm or public recommendation change.

## Native verification

Pixel 7 emulator, Expo Go, separate loopback Uvicorn on 8018 with seed and OFF disabled and a fresh disposable copy. The review used separate Metro instances including 8095 for the final rounded-warning check. Captures are native PNGs, full frames or top regions excluding the profile and history. Unsanitized working captures remain local in ignored `outputs/phase2b4a`. The preserved profile was a test fixture. No account data was used.

| Scenario | Result | Evidence |
|---|---|---|
| Eligible and verification limitation | Passed | [Cookies, 49 Limit](phase-2b4a-screens/full.png) |
| Missing ingredients and supported highs | Passed | [Nissin](phase-2b4a-screens/provisional.png), [rounded ice cream facts](phase-2b4a-screens/rounded.png) |
| Missing core nutrition | Passed | [Mayonnaise](phase-2b4a-screens/partial.png) |
| Unknown | Passed | [Happydent](phase-2b4a-screens/unknown.png) |
| Corrected explanation and disabled controls | Passed | [Same mayonnaise with score and rank](phase-2b4a-screens/disabled.png) |
| Source claim, unknown origin and contradiction | Passed | [Claim](phase-2b4a-screens/claim-detail.png), [vegan and honey](phase-2b4a-screens/conflict.png) |
| Both packaging patterns | Passed | [Street](phase-2b4a-screens/address.png), [telephone](phase-2b4a-screens/phone.png) |
| Potential false negative, expandable controls and scrolling | Passed | [Roasted peanuts](phase-2b4a-screens/peanut-detail.png) |
| Existing warning retained | Passed | Observed the original carmine and peanut alerts with previews enabled. Screenshots exclude selections. All-option comparison also passed. |
| Legacy response | Passed | [Synthetic 00000024](phase-2b4a-screens/legacy.png) via isolated fixture on 8016, no unsupported classification or rating |
| Increased font, 1.45 | Passed after fixes | [Home](phase-2b4a-screens/home-final.png), [eligible](phase-2b4a-screens/large-final.png), [partial](phase-2b4a-screens/large.png). Fixed scan instruction clipping and crowded ring using flexible layout and text. Restored 1.0. |
| Network failure | Passed | [Reverse mapping temporarily removed](phase-2b4a-screens/network.png), then restored |
| Explicit demo | Passed | [Fictional sample](phase-2b4a-screens/demo-item.png) |
| Physical device, release build, TalkBack spoken output, historical client binaries, independent scientific validation | Not Tested | Separate validation required |

## Automated verification and reproduction

- Backend **415 passed**. One existing Starlette TestClient/httpx deprecation warning. Mobile **51 passed**. TypeScript passed. Ruff lint passed and changed-file formatting passed for all seven Python files. Git whitespace checks covered the whole diff. No project mobile formatter was installed or added.
- SQLite integrity returned ok and foreign-key checks returned no violations on the isolated baseline, verified, 2C.1, two 2C.3 and 2B.4A copies. Compared all product and submission rows including stored scores to the unmigrated baseline. Compared all 666 events where migrated against the verified copy. All 142 cells matched the frozen Phase 2B.1 CSV.
- All 930 normal HTTP results matched the pre-edit baseline after restoring only the approved reason strings. All 930 opt-in results differed from normal only by the projection. All 930 passed the actual TypeScript decoder and rating gate. The historical product/score/rank SHA-256 after reversing only approved wording was `0be87c0877ad6e785e9202ff114dfc28188501f63daceee505e899822bef4217`. Public diet/allergy alert hash matched the historical digest. Including every condition, before and after also matched. A second generation of the five derived reports matched byte for byte.
- Unchanged SHA-256 before and after verification

| File | SHA-256 |
|---|---|
| backend/data/products.db | `1928f355d06c000a2b9a5640af0eaa55aed7acd50c894655ef69de43cd6640de` |
| backend/data/catalogue.json | `81c50620b2e9c679f35659f4d6d1afbd339a3597f30265be1c16deb3ad9cc02b` |
| Phase 1C products.smoke.db | `63cdc3685e046e0d407abe914b9f9fe8c94c4322a3810127221e1ed35a198b10` |
| Phase 1C smoke-test-report.json | `1e10b91a095b7a282c27b3ce99ce8a1316f7df835a7ec731f4367fbf2798b9d6` |

Use the existing local copies from this review. The analysis opens the input read-only and runs against an in-memory backup. A catalogue-only restore lacks the event history needed for the exact full-response digest. The explanation file is the reviewed before/after fixture. To independently reconstruct it, compare lookup reasons ordered by barcode on the same isolated snapshot at 30bb29c and the new branch. The regression test reverses only the enumerated strings and checks the original immutable digest.

```powershell
Set-Location backend
$env:DATABASE_PATH = ':memory:'
$env:OFF_ENABLED = 'false'
$env:SEED_SAMPLES = 'false'
$env:SCANBITE_TEST_ISOLATED_COPY = '../outputs/phase2b2/baseline.db'
$py = '.venv/Scripts/python.exe'
& $py -m pytest -q
& $py -m ruff check app scripts tests
& $py -m ruff format --check scripts/readiness.py app/declaration_recovery.py app/declaration_review.py app/main.py app/scoring/engine.py tests/test_readiness.py tests/test_evidence_catalogue.py
& $py -m scripts.readiness ../outputs/phase2b4a/resume.db ../outputs/phase2b4a/replay
Set-Location ../mobile
npm.cmd run typecheck
npm.cmd run test:logic
Set-Location ..
git diff --check 30bb29c HEAD
```

## File inventory and local changes

- `a9903f3` changes backend/app/scoring/engine.py wording, backend/tests/test_evidence_catalogue.py digest verification and the explanations fixture linked above.
- `0ee0032` adds backend/app/declaration_recovery.py guarded matches, wires optional policy selection in backend/app/declaration_review.py and backend/app/main.py and adds backend/tests/test_readiness.py nutrition and declaration fixtures.
- `e751c0e` updates mobile/src/config.ts control parsing, api/client.ts product query, api/declarations.ts policy decoding, api/evidence.ts usable facts, api/preview.ts local presentation and warning comparisons, api/declarations.test.ts regression tests, components/DeclarationCard.tsx gated tabs and source evidence, screens/ResultScreen.tsx preview and warnings, screens/HomeScreen.tsx history and wrapping, and screens/SearchScreen.tsx list suppression.
- `03d0eb1` adds backend/scripts/readiness.py and the five linked impact, product, warning, case and additional review reports. Earlier registers remain intact.
- The closing documentation commit adds this review and the 17 linked PNG files under `docs/phase-2b4a-screens/`.
