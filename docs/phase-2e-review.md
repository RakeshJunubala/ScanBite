# ScanBite Phase 2E mobile review

31 December 2026 · Engineering review · Local only

**Recommendation.** Review the mobile work and run the [owner Android check](phase-2e-android.md) before deciding on a push or wider use. No automated failure remains. Camera performance on physical packs, release behaviour and spoken accessibility remain open.

## Phase 2D closure and repository

The previous session pushed the approved Phase 2D work. On resume, local HEAD, GitHub branch feature/phase2d-recommendation-intelligence and the [Actions run](https://github.com/RakeshJunubala/ScanBite/actions/runs/52795287597) all matched `71274c3f7af29bd0689914b91263aa7c826afa2e`. Backend and mobile-logic both succeeded. Phase 2D is closed at engineering level. The tree was clean, with no partial UI changes or baseline captures to replace. The new local branch `feature/phase2e-mobile-ui-ux` starts at that exact SHA.

| Local commit | Scope |
|---|---|
| 2089722 | Design tokens, shared components and presentation tests |
| 1c06ca9 | Navigation, scanning, profile, search and history |
| 2851c55 | Product hierarchy, nutrition and comparisons |
| fd9eb56 | Verification script, results, native evidence, data backlog and phone runbook |
| This report | Review and inventory |

No Phase 2E push or remote Phase 2E CI. No merge, deployment, dependency upgrades, data migration, altered methodology or rating thresholds. No activation of pilot-1, recommendations, dietary or allergen classifications or the five held warning corrections in production. Phase 1C remains open. Phase 2F has not started.

## Audit and design choices

Before material screen edits, I inspected the native stack, ProfileProvider, storage, result loader, search and recommendation clients, existing SVG logo and icon set, imagery fallbacks, score, evidence, declaration and alert components. I captured onboarding, home, scanner and permission paths, manual entry, search, history, profile and result sections on the Pixel 7. History was embedded on Home. Profile editing shared onboarding. The old keyboard obscured the manual sheet, the scanner had no permanent-denial route, name rows truncated, error copy promised future features, search had no editable results query and history showed eight entries despite 30 being stored. Fixed heights and a large rating explanation delayed access to alerts. Nutrition omitted unavailable rows and comparison details lacked clear source identity.

### Shared design system

- Use #146C43 for actions, #E8F5EE for selected surfaces, #172B23 for primary text and #F5F7F6 for the page. Keep the approved SVG and original #1D5C43 logo fill. The packet drawing is decorative. System typography uses 28, 18, 16 and 14 point hierarchy with natural scaling. Spacing steps are 4, 8, 12, 16 and 24. Main pages cap content at 680 dp.
- Shared white cards, rounded borders, labelled icons, 48 dp minimum action targets, 52 dp primary buttons, outlined inputs and notices provide visual consistency. Selected controls expose state. Collapsible controls report expanded state. Loading uses a spinner and text. Errors offer recovery where possible.
- Great, Good, Limit, Avoid and unknown retain written labels. Use green, lighter green, amber, red and neutral treatments respectively. Preserve the original 75, 50 and 25 boundaries. Unknown scores never become zero. The compact layout uses text in place of the fixed ring at widths below 360 dp or font scales above 1.2.

### Navigation and screens

- The existing native stack hosts Home, Search, Scanner, History, Onboarding and Result. A shared bottom bar appears on Home, Search and History. Changing between Search and History replaces the sibling route. Home pops to root. Scan and Profile open focused tasks with Back or Cancel. Successful scans replace the scanner. Opening another product pushes its barcode-keyed result. First-run completion resets to Home. No new navigation package.
- Home has the approved logo, a single scan panel, search shortcut, last three scans, private alert settings and explicit demo affordance. The History route shares the history implementation, displays up to 30 local entries, filters sample versus real products and honours the live mode check before presenting cached numbers. Clear remains destructive only after confirmation. The profile editor reuses setup, keeps choices in SecureStore and retains deletion. The Home screen no longer lists sensitive choices.
- Search supports name and brand using the original API. Exact 8, 12 or 13 digit inputs go through the existing barcode lookup and validation. Editable queries, cancellation, fallback images, full names, rating availability, empty guidance and retry replace the fixed result list.
- Scanner retains EAN-8, UPC-A and EAN-13, the one-result latch, rearming, torch and automatic detection. A responsive frame and higher contrast instructions support the camera. Permission fallback includes Android settings and manual entry. The full-screen manual form places its controls above the keyboard and suspends camera preview. Lookup has separate invalid, missing, upstream unavailable and offline messages.
- Product identity and rating lead. Method, scale and category detail expand on request. Alerts precede the nutrition summary. Evidence disagreements remain prominent. High facts stay visible with unavailable scores and closed details. The full table shows energy, total and saturated fat, trans fat, sugar, added sugar, sodium, fibre and protein. Missing or unusable core data remains unavailable. Preserve the per-100 g or per-100 ml basis. A valid food serving in grams permits proportional display. No gram-to-ml conversion for drinks. The redesigned table omits former daily-reference bars and shows existing levels on the original basis only.
- Ingredients expand to the original selectable text. Reported allergens and traces remain visible. Additive detail and existing restricted citations are retained. Evidence expands to source, verification, freshness, disagreement and origin limitations. The existing development-only declaration card remains gated, including compound and quantity observations. No new parsing or dietary verdicts.
- Default mode keeps category alternatives and labels their limitations. Controlled review uses the existing five-point engine, local preference ordering and device-only warning filters. Direct, adjacent and browse-only groups stay separate. Expanded comparisons identify both products, show equal values, missing measurements, valid absolute and percentage changes and visible disadvantages. Optional fat and added-sugar values are factual only. Eligibility, preparation guards and ranking are unchanged. Example 8901063004139 to Slurrp Farm Choco Ragi yields +41 rating points with 11 g less sugar and 56.4 mg more sodium per 100 g. These are measured differences, with no health outcome implied.

## Native evidence and verification

Pixel 7 emulator-5580, Expo Go, 1080 × 2400 at 420 dpi unless specified. The [screenshot directory](phase-2e-screens/) contains 15 baseline and 36 final native PNGs. Privacy crops remove unrelated content. Isolated storage names allowed first-run testing without clearing saved preferences. Selected warnings and recent items shown in the controlled set belong to scripted fictional choices and catalogue lookups. No private owner profile or raw storage export is included. Storage keys were restored before the final suites. Some captures predate small layout refinements, including manual input focus and narrow additive wrapping.

| Scenario | Status | Captures | Observation |
|---|---|---|---|
| Setup and profile | Passed | [before-setup](phase-2e-screens/before-setup.png) · [setup](phase-2e-screens/setup.png) · [before-profile](phase-2e-screens/before-profile.png) · [profile](phase-2e-screens/profile.png) | Skip and profile save worked. Local warning selection survived a reload. |
| Home and history | Passed | [before-home](phase-2e-screens/before-home.png) · [home](phase-2e-screens/home.png) · [before-history](phase-2e-screens/before-history.png) · [history](phase-2e-screens/history.png) | Empty history and later a local scan. Dedicated history, full name, return navigation. |
| Permission and frame | Passed | [before-scanner](phase-2e-screens/before-scanner.png) · [permission](phase-2e-screens/permission.png) · [before-camera](phase-2e-screens/before-camera.png) · [camera](phase-2e-screens/camera.png) | Manual fallback and one-time permission reached a virtual camera with torch control. |
| Manual entry | Passed | [before-manual](phase-2e-screens/before-manual.png) · [before-entry](phase-2e-screens/before-entry.png) · [manual](phase-2e-screens/manual.png) · [keyboard](phase-2e-screens/keyboard.png) | Keyboard previously covered the form. Final entry remained visible with digits and Look up. Enter opened the lookup. |
| Search | Passed | [before-search](phase-2e-screens/before-search.png) · [search](phase-2e-screens/search.png) · [empty](phase-2e-screens/empty.png) | Cookie results, no matches, exact code path and placeholder support. |
| Eligible result | Passed | [before-result](phase-2e-screens/before-result.png) · [result](phase-2e-screens/result.png) | Identity, numerical rating, synthetic local alert and high nutrient facts. |
| Nutrition | Passed | [before-nutrition](phase-2e-screens/before-nutrition.png) · [nutrition](phase-2e-screens/nutrition.png) | Measured values, units and unavailable fields. |
| Ingredients and evidence | Passed | [before-ingredients](phase-2e-screens/before-ingredients.png) · [ingredients](phase-2e-screens/ingredients.png) · [before-evidence](phase-2e-screens/before-evidence.png) · [evidence](phase-2e-screens/evidence.png) | Long text, unknown review dates, source and additive origin uncertainty. |
| Recommendations | Passed | [before-recommendations](phase-2e-screens/before-recommendations.png) · [direct](phase-2e-screens/direct.png) · [adjacent](phase-2e-screens/adjacent.png) | Same-purpose direct and different-type adjacent sections. Trade-offs remain above expansion. |
| Comparison and navigation | Passed | [before-compare](phase-2e-screens/before-compare.png) · [compare](phase-2e-screens/compare.png) · [deep](phase-2e-screens/deep.png) | Values and directions followed by successful navigation to the selected product. |
| Withheld results | Passed | [provisional](phase-2e-screens/provisional.png) · [partial](phase-2e-screens/partial.png) · [unknown](phase-2e-screens/unknown.png) · [browse](phase-2e-screens/browse.png) | 7622202225598, 8901030872693 and 89000816. Missing ingredients, missing sugar, unknown rating and browse-only discovery. |
| Invalid and missing | Passed | [invalid](phase-2e-screens/invalid.png) · [missing](phase-2e-screens/missing.png) | 12345678 failed validation. 12345670 reached the catalogue-miss state. |
| Offline and retry | Passed | [offline](phase-2e-screens/offline.png) · [retry](phase-2e-screens/retry.png) | Removing API forwarding caused a connection error. Restoring it and tapping retry recovered the item. |
| Stale requests | Passed | [stale](phase-2e-screens/stale.png) | A local handler delayed 8901063004139 comparisons seven seconds. The 89000816 response returned first. The earlier response arrived last and did not replace the newer result. |
| Large text and long names | Passed | [long](phase-2e-screens/long.png) · [small-home](phase-2e-screens/small-home.png) · [small-long](phase-2e-screens/small-long.png) | 840 × 1866 at 420 dpi, about 320 dp wide and 1.45× text. The 70-character name wraps and the missing image falls back. |
| Large viewport | Passed | [large-home](phase-2e-screens/large-home.png) · [large-result](phase-2e-screens/large-result.png) | 1080 × 2400 at 240 dpi, 720 dp wide, normal font scale. Content remains centred. |
| Default mode | Passed | [default](phase-2e-screens/default.png) · [legacy](phase-2e-screens/legacy.png) | Legacy lab, review flags off, original alerts including multiple simultaneous warnings observed. Server log shows alternatives only. |
| Demo | Passed | [demo-home](phase-2e-screens/demo-home.png) · [demo](phase-2e-screens/demo.png) | Explicit demo badge and fictional product with no controlled comparison. |

### Accessibility and limitations

**Passed** for sampled text contrast, non-colour rating labels, accessible button names, touch expansion, scrolling, Android Back, keyboard submission and inspected focus order. Tab placed focus on Back. Android UI Automator listed Back, Scan, method, nutrition, ordering controls, named comparison, open product and show more in that sequence. Inspected buttons had at least 48 dp height before viewport clipping. The key palette pairs tested meet a 4.5 contrast ratio. The drawer of ordering choices scrolls horizontally on narrow screens.

**Not Tested** for TalkBack spoken output (emulator launched with audio disabled), physical camera recognition and torch illumination, release build, iOS, permanent-denial round trip and exhaustive keyboard or screen-reader traversal. These checks establish no accessibility certification. Virtual camera preview and manual entry cannot establish physical recognition accuracy. Conflict-specific and structured declaration details retain prior logic and automated coverage without a fresh native fixture for every combination. Font scale, size and density were restored and temporary review services and port mappings stopped.

## Regression record

| Check | Result |
|---|---|
| Backend and mobile | 425 pytest passed, 64 mobile logic passed, zero skipped in mobile. Existing Starlette TestClient deprecation warning. |
| Static checks | TypeScript passed, Ruff lint and changed Python formatting passed. Git whitespace and manual TS/TSX formatting review passed. No configured mobile formatter. |
| Preservation | SQLite integrity ok, no foreign-key violations. All 930 products including stored scores, 127 submissions and 666 isolated evidence events matched reference rows. All 142 eligibility cells matched. |
| Default and controlled API | 930 each including rollback and mobile decoding. Public warning comparisons matched. 861 measured high facts preserved. |
| Phase 2D | 2,790 threshold evaluations. Rating replay, examples, inspection, impact and per-product results matched frozen SHA-256 values. Timings naturally differ. At five points 132 sources retained 833 numerical suggestions. |
| Maintained files | Database, catalogue, Phase 1C smoke database and report all matched the previous SHA-256 values. See [exact digests and counts](phase-2e-verification.json). |

Five new mobile tests cover destination selection, stack behaviour, missing measurements and units, contrast and layout, and development gating. An intermediate run correctly identified the temporary SecureStore key. The complete suite passed after restoring both storage files. The logo, API/configuration modules, profile and history stores, lockfile and policy code match 71274c3.

## Reproduce the checks

From the repository root in PowerShell, use the existing dependencies, isolated snapshots and a new or scratch report folder. The script reads the archived baseline and verified snapshots under outputs/phase2b2 and compares against the frozen reports. Do not substitute maintained files for the disposable snapshot.

```powershell
Set-Location backend
$env:DATABASE_PATH = ':memory:'
$env:OFF_ENABLED = 'false'
$env:SEED_SAMPLES = 'false'
$env:SCANBITE_TEST_ISOLATED_COPY = '../outputs/phase2b2/baseline.db'
$py = '.venv/Scripts/python.exe'
$db = '../outputs/phase2b4b/recommendations.db'
$out = '../outputs/phase2e/replay'
& $py -m pytest -q
& $py -m ruff check app scripts tests
& $py -m ruff format --check scripts/mobile_review.py
& $py -m scripts.verify_ratings $db $out
& $py -m scripts.evaluate_recommendations $db $out
& $py -m scripts.mobile_review $db $out
Set-Location ../mobile
npm.cmd run typecheck
npm.cmd run test:logic
Set-Location ..
git diff --check 71274c3 HEAD
```

## Complete file inventory

| Paths | Purpose |
|---|---|
| mobile/package.json | Register the presentation test only. |
| mobile/src/theme.ts, mobile/src/presentation.ts, mobile/src/presentation.test.ts | Tokens, pure navigation and measurement helpers, targeted tests. |
| mobile/src/components/Icon.tsx, ui.tsx, Score.tsx, ScanArt.tsx | Dock icons, controls, notices, adaptive rating pills, decorative packet. |
| mobile/src/navigation/Dock.tsx, RootNavigator.tsx, types.ts | Native stack destinations and bottom navigation. |
| mobile/src/screens/HomeScreen.tsx, OnboardingScreen.tsx, ScannerScreen.tsx, SearchScreen.tsx | Home and history, setup and editing, scan and manual flow, editable search. |
| mobile/src/screens/ResultScreen.tsx, mobile/src/components/Nutrition.tsx, Recommendations.tsx | Result hierarchy, measured nutrition and expanded comparisons. |
| backend/scripts/mobile_review.py | Read-only data and regression verification. |
| docs/phase-2e-screens/ | All 51 PNGs indexed in the scenario table. |
| docs/phase-2e-verification.json, docs/phase-2e-data-quality.md | Reproducible checks and [Phase 3 queue](phase-2e-data-quality.md). |
| docs/phase-2e-android.md, docs/phase-2e-review.md | Physical testing steps and this report. |

## Next decisions

Keep Phase 3 data remediation separate. The register identifies 17 salt and zero-sodium records, including 16 already held from numerical comparisons. No label was changed. After review, prioritize Phase 2F search relevance, spelling and brand variants, barcode miss recovery, and a privacy-aware correction workflow with explicit user submission and status. Consider local favourites separately. No accounts, analytics, OCR or cloud profile storage were added.
