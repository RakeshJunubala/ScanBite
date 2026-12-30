# Phase 2B.4B controlled rating integration

30 December 2026 · Local engineering review · Production activation prohibited

## Closure and scope

Pushed the approved Phase 2B.4A branch to RakeshJunubala/ScanBite. The remote head matched `deb7769c54ebdb74208ca2c62b4d4534f30f4b61`. [Actions run 52769955042](https://github.com/RakeshJunubala/ScanBite/actions/runs/52769955042) passed backend and mobile-logic. Created `feature/phase2b4b-rating-eligibility` at that commit after both passed. This branch is local pending review.

The controlled integration uses the existing pilot-1 decision and 0.2.1-draft scores. No production switch, deployment, merge, minimum-client enforcement, dependency change, maintained migration or Phase 2D work. Phase 1C stays open. Dietary, allergen and metadata correction previews were off throughout this integration. [Prior investigations](phase-2b4a-review.md) and the [warning register](phase-2b4a-warnings.jsonl) remain intact, including 1,381 possible downgrades across 444 real products, 258 direct differences, six unknown priority cases, unresolved vocabulary, additive and origin issues and five pending corrections.

## API and activation

The regular app constructs the legacy service. No client preference, query, environment flag or header enables backend enforcement. Only the dedicated loopback lab command explicitly selects the memory-only service. It accepts an existing disposable DB under outputs/phase2b4b, opens it read-only and copies it into memory. The lab disables OFF, demo seeding and administrative submissions. An omitted mode or explicit legacy selects the default service. Invalid modes fail before listening. Stop the process and restart in legacy mode for rollback. No rescore or persistent state change is required.

Controlled responses add `score.rating` with independent version `1.0.0`, policy `pilot-1`, state and boolean withheld. The direct score route uses the same marker at the root of its score object. Health advertises the version and policy. The original shadow assessment is retained for consistency checking. Controlled responses use no-store.

| State | Presentation |
|---|---|
| eligible | Original numerical score, verdict, measured facts and verification limitation |
| provisional_nutrition | Nutrition available, ingredient declaration incomplete |
| partial_nutrition | Available measurements and specific missing core nutrients |
| unknown | Insufficient or invalid information with original facts retained |

For the last three states the nested number and rank are null, the V1 verdict uses the neutral unknown sentinel, and no numerical comparison is offered. The nutrition subtotal is null, numeric penalties are neutral placeholders, and caps are empty. The contract retains processing facts, additives, measured highs, source evidence and original facts. A null composite never becomes zero. Completeness does not establish independent verification or scientific validity.

The same projection covers initial source fetch after sanitization, cached lookup, optional review, search, alternatives, direct scoring and the submission response. Tests used an injected fake source and an in-memory administrative fixture. Health and additive metadata expose no product scores. There is no independent rank endpoint. Review options cannot downgrade enforcement. Suppressing all processing facts initially changed the local hydrogenated-fat alert input. The correction preserves keys and labels while stripping penalties. Every profile option now compares equal. A second correction handles missing ingredient copy before checking the intentionally null number.

### Comparisons and cache behavior

In controlled mode, use the same category and sample partition, admit only eligible peers whose computed and stored numbers agree, filter before limiting, then return strictly higher scores in descending order with name and barcode tie breaks. Suppress ranks below eight members and compare strictly lower scores against all other eligible peers. The memory index refreshes when the single SQLite connection's total change count changes. This design targets the isolated snapshot. Multiworker invalidation and performance require separate production validation. Controlled search uses alphabetical order to avoid disclosing hidden scores via sorting. Legacy SQL and scoring remain untouched.

The mobile decoder preserves legacy responses, checks contract and shadow consistency, and suppresses unknown versions, inconsistent numbers and mixed-mode comparisons. The app distinguishes unavailable comparisons from an empty eligible set. Home checks backend mode on focus without sending history or profile selections. Local history carries the marker with each new item. Legacy entries in controlled mode, mismatched entries after rollback and unavailable mode checks show Open to recheck. This conservative offline behavior can temporarily hide an old rating. A fresh scan replaces the entry. Demo uses its own local data. Existing request generation guards cover alternative completion and failure, and abandoned Home reads are ignored.

Historical source at `dae4296` handles null in ScoreRing, ScorePill and VerdictScale, has an unknown verdict style and guards nutrition breakdown. Phase 2C.3 fixture payloads and the Phase 2B.4A API were also exercised. No installable historical ScanBite binary was found in the tracked tree or local outputs. Online clients on the lab cannot recover a withheld score by requesting V1. Previously distributed offline history, already-open screens or clients using a separate old server cannot be revoked by this boundary. Require a coordinated cutover, cache expiry and fresh sessions, historical binary testing, endpoint retirement or an upgrade strategy for unsafe versions before any production decision. No minimum version is imposed here.

## Catalogue comparison

[Machine-readable comparison for 930 products](phase-2b4b-comparison.jsonl) contains identity, population, stored and served numbers, decision, reason, both ranks, ordered top-three alternatives, warning and rollback checks. Rows are separated by the population field. A second run reproduced the file byte for byte.

| Real products | Legacy | Controlled | Rollback |
|---|---:|---:|---:|
| Numerical ratings | 735 | 532 | 735 |
| Products with a rank | 583 | 425 | 583 |
| Products with higher alternatives | 586 | 416 | 586 |

All 922 real records matched the simulation, including 532 eligible, 115 provisional, 88 partial and 187 unknown. Exactly 203 existing numbers were withheld. Seven eligible anchors lost their last higher option, 343 retained percentages changed and 485 ordered top-three lists changed. All eight samples remained eligible. Three had higher alternatives and none had a rank. No sample crossed into real recommendations.

For example, Pichkoo ketchup 8901058016222 keeps 53. Its sole higher candidate was mayonnaise 8901030872693, whose missing sugar withholds 92. The comparison moves from 96% in a category of 27 to 100% against the other 19 eligible peers. The cookie result has two higher eligible choices instead of three.

## Tests and preservation

- Backend 420 passed with one existing Starlette TestClient/httpx deprecation warning. Mobile 54 passed. TypeScript, Ruff lint, Ruff formatting on all five changed Python files and Git whitespace checks passed. Mobile formatting was reviewed manually. No formatter dependency was added.
- Default, controlled and rollback each exercised all 930 HTTP lookups, alternative requests and actual mobile decoding. All 930 controlled review requests matched the base projection after removing the optional review. Six search queries per mode were compared to corresponding product projections. Full legacy and rollback response, recommendation and profile alert sets matched exactly. The default all-option alert digest matched Phase 2B.4A. All 861 high negative facts survived. No tested controlled response leaked a withheld number or reconstructable breakdown.
- SQLite integrity ok and no foreign-key violations on isolated copies. All 930 product and 127 submission rows matched the baseline, all 666 evidence events matched the migrated reference, and all 142 frozen eligibility cells matched. Stored numbers matched across all modes. The disposable lab DB and source SQLite snapshot shared digest `d4246b0cdd47037a94c1d74c9ec28311053f3f2803173f51a70f5bf178a4c561`.
- SHA-256 remained unchanged for all protected files.

| File | SHA-256 |
|---|---|
| backend/data/products.db | `1928f355d06c000a2b9a5640af0eaa55aed7acd50c894655ef69de43cd6640de` |
| backend/data/catalogue.json | `81c50620b2e9c679f35659f4d6d1afbd339a3597f30265be1c16deb3ad9cc02b` |
| Phase 1C products.smoke.db | `63cdc3685e046e0d407abe914b9f9fe8c94c4322a3810127221e1ed35a198b10` |
| Phase 1C smoke-test-report.json | `1e10b91a095b7a282c27b3ce99ce8a1316f7df835a7ec731f4367fbf2798b9d6` |

### Reproduce from the existing isolated copies

```powershell
Set-Location backend
$py = '.venv/Scripts/python.exe'
$env:DATABASE_PATH = ':memory:'
$env:SEED_SAMPLES = 'false'
$env:OFF_ENABLED = 'false'
$env:SCANBITE_TEST_ISOLATED_COPY = '../outputs/phase2b2/baseline.db'
& $py -m pytest -q
& $py -m ruff check app scripts tests
& $py -m ruff format --check app/main.py app/rating.py scripts/rating_lab.py scripts/verify_ratings.py tests/test_rating.py
& $py -m scripts.verify_ratings ../outputs/phase2b4b/lab.db ../outputs/phase2b4b/replay
Set-Location ../mobile
npm.cmd run typecheck
npm.cmd run test:logic
Set-Location ..
git diff --check deb7769 HEAD
```

## Pixel 7 emulator and Expo Go

Passed means observed in development only. Screenshots are native frames or privacy-screened regions. Profile selections and unrelated history were excluded. The history excerpt shows only the test product. Raw captures and the synthetic unsupported-version server are local under ignored outputs/phase2b4b. Activation and rollback switched the emulator's reverse mapping between independent instances of the same snapshot. The lab processes and temporary mappings were stopped after testing and font scale restored to 1.0.

| Scenario | Status | Evidence |
|---|---|---|
| Eligible, measured high and eligible rank | Passed | [Cookies](phase-2b4b-screens/eligible.png) |
| Missing ingredients, supported saturated and trans fat highs | Passed | [Ice cream](phase-2b4b-screens/provisional.png) |
| Missing sugar after activation | Passed | [Mayonnaise](phase-2b4b-screens/partial.png) |
| Unknown | Passed | [Happydent](phase-2b4b-screens/unknown.png) |
| Search suppression | Passed | [Mixed results](phase-2b4b-screens/search.png) |
| Previously rated history | Passed | [Recheck prompt](phase-2b4b-screens/history-active.png) |
| Eligible alternatives | Passed | [Two candidates](phase-2b4b-screens/filtered.png) |
| Changed category and loss of last alternative | Passed | [Ketchup](phase-2b4b-screens/last.png), [empty state](phase-2b4b-screens/last-empty.png) |
| Missing mode, legacy API and corrected explanation | Passed | [Default legacy](phase-2b4b-screens/legacy.png) |
| Unsupported contract | Passed | [Synthetic version 99.0.0](phase-2b4b-screens/unsupported.png) with number withheld |
| Malformed activation | Passed | CLI rejected invalid mode with exit 2 before binding. [Emulator connection error](phase-2b4b-screens/malformed.png). |
| Rollback | Passed | [92 Great with partial wording](phase-2b4b-screens/rollback.png) |
| Network failure and explicit demo | Passed | [Offline](phase-2b4b-screens/offline.png), [demo sample](phase-2b4b-screens/demo.png) |
| Increased font | Passed | [145% text layout](phase-2b4b-screens/large.png) |
| Existing diet and allergy warnings | Passed | Observed on the test profile with active results. Profile rows excluded from exports. All-option comparison passed. |
| Historical binary, physical device, release build, TalkBack speech, independent scientific validation | Not Tested | Separate validation remains required |

## Physical Android runbook for the owner

1. Use a dedicated test phone with USB debugging and Expo Go. Select its serial with adb devices. Keep the existing Phase 1C server and ports separate. Run the following from the repository root in separate PowerShell terminals. Replace SERIAL with the test device identifier.
2. Start the disposable legacy backend.

```powershell
Set-Location backend
.venv/Scripts/python.exe -m scripts.rating_lab ../outputs/phase2b4b/lab.db --mode legacy --port 8019
```

3. Connect only the test phone over USB and start Metro.

```powershell
adb -s SERIAL reverse tcp:8019 tcp:8019
adb -s SERIAL reverse tcp:8100 tcp:8100
Set-Location mobile
$env:EXPO_PUBLIC_API_URL = 'http://127.0.0.1:8019'
$env:EXPO_PUBLIC_DEMO_MODE = 'false'
$env:EXPO_PUBLIC_DECLARATION_REVIEW = 'false'
$env:EXPO_PUBLIC_RATING_REVIEW = 'off'
$env:EXPO_PUBLIC_DIET_REVIEW = 'off'
$env:EXPO_PUBLIC_ALLERGEN_REVIEW = 'off'
$env:EXPO_PUBLIC_WARNING_REVIEW = 'off'
node node_modules/expo/bin/cli start --localhost --port 8100
```

4. Open `http://127.0.0.1:8019/health` on the phone, then `exp://127.0.0.1:8100` in Expo Go. Use only fictional profile choices. Scan 8901030872693 and record 92 Great with qualified wording.
5. Stop only the lab backend and repeat its command with `--mode pilot-1`. Check health for version 1.0.0 and pilot-1. Reload Expo Go. Confirm the history recheck prompt, then rescan mayonnaise. Confirm no number, missing sugar, search suppression and existing warnings. Try 8906131685029, 8901030735097, 89000816 and 8901058016222 against the screenshots. Check camera, large text, TalkBack and offline behavior.
6. Restart with `--mode legacy`, reload, rescan and confirm the corrected 92 result. Record actual outcomes separately. Stop Metro and lab with Ctrl+C, remove the two mappings with `adb -s SERIAL reverse --remove tcp:8019` and `adb -s SERIAL reverse --remove tcp:8100`. Restore device settings. Do not upload profile-bearing captures.

## Inventory and handoff

- `1f88d57` — backend/app/main.py selects response models and controlled health and cache behavior. backend/app/rating.py applies projection and peer filtering. backend/scripts/rating_lab.py isolates startup. backend/tests/test_rating.py exercises source caching, submissions, scoring, configuration, rollback and peer invalidation.
- `94d6399` — under mobile/src, api/types.ts defines the marker, api/rating.ts checks responses and comparison eligibility, api/client.ts decodes responses and queries health, api/evidence.ts identifies controlled evidence, api/preview.ts handles redacted provisional results and api/declarations.test.ts covers compatibility and history. history/storage.ts persists markers. screens/HomeScreen.tsx, SearchScreen.tsx and ResultScreen.tsx present the contract. screens/resultLoader.ts guards completion and failure of comparisons.
- `681feb0` — backend/scripts/verify_ratings.py produces the linked catalogue comparison. The closing documentation commit contains this report and 16 screened images.

**Rating eligibility** — Go for isolated engineering use only. No-go for production pending binary and offline cache controls, independent validation, physical and release checks and operational testing.

**Dietary classifications** — No-go. Preserve source uncertainty and unresolved origin decisions.

**Allergen and intolerance classifications** — No-go. Preserve all existing alerts pending direct-warning and independent evidence review. The five metadata corrections remain inactive.

**Proceed to Phase 2D planning** with an eligibility-aware recommendation baseline. Start with candidate quality, product comparability, clear explanations and measurable coverage on the frozen catalogue. Keep safety review as an independent release gate. No general intelligence-hardening phase or Phase 2D implementation is included here.
