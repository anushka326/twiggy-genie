# Phase 5C verification and handoff

24 December 2026 · Windows · local development

**Implemented and verified locally.** The [personal test guide](MANUAL_TESTING_GUIDE.md), [98-row tracker](MANUAL_TEST_RESULTS.csv) and [six-minute competition demo](DEMO_WALKTHROUGH.md) are ready. Every personal result starts as `NOT_RUN`. The automated results below are separate.

## What changed

### Dish recognition

The old `Food` component chose the first matching substring, then fell back to cuisine. `vada` selected Idli even in Vada Pav. `puri` grouped Bhel Puri with Pani Puri. Street Food supplied that same photo for an unrecognized Chicken Kathi Roll or Dabeli. Discover also used the cheapest eligible dish as the restaurant photo, so a filter could change the venue image.

The read-only [inventory](DISH_IMAGE_INVENTORY.md) joins each normalized identity with its type, previous mapping, count, asset path and generation source. The original archive and all six members passed the fingerprint check. No dataset or database schema edits were needed.

| Inventory measure | Result |
| --- | ---: |
| Official rows / unique raw names | 3,000 / 230 |
| Normalized dishes | 46 |
| Vegetarian / egg / non-vegetarian identities | 32 / 3 / 11 |
| Dedicated / compatible variant / neutral fallback identities | 45 / 1 / 0 |
| Known misleading mappings after review | 0 |
| Additional supported roll outside the dataset | 1 |

Each identity occurs as a base name and four labelled variants. The 184 suffixed names share their specific base image. The regional qualifier in **Veg Thali (Coastal)** remains part of the key. Its image is a compatible vegetarian thali with no claim of exact coastal accompaniments. Paneer Kathi Roll is an extra registry example and has no official row. No menu item was added.

The browser uses an exact normalized identity and checks `veg_type`. Unexpected names, conflicting dietary classes and image errors get a neutral bowl. This applies to menus, Genie, cart, previews, receipts, tracking and order history. Photos illustrate dishes. They cannot confirm ingredients, quantities, allergen absence or precise preparations.

Built-in ImageGen produced [four original sheets](IMAGE_PROMPTS.md). All panels were inspected visually for subject and arrangement, including the paneer and chicken wraps, puffed rice versus hollow puris, several biryanis and different dosa preparations. Selected tiles were exported with temporary Sharp 0.35.6 as lazy local WebP files with dimensions. The app has no new runtime dependency. [47 dish photos](../frontend/public/food/dishes/) use 1,354,904 bytes and [16 restaurant covers](../frontend/public/food/restaurants/) use 471,660 bytes. The generated source sheets stay outside the project.

`RestaurantImage` chooses one of two unbranded representative interiors or storefronts for each of the eight cuisines. A deterministic ID calculation rotates covers across the catalogue’s frequent eight-ID pattern. A given restaurant keeps the same cover in search, menu and chat, even when the example dish changes. Repeats can occur in a long list. These are illustrations of venue types, without any claim of a real location or commercial affiliation.

### Geography and pricing

All 120 restaurants have `city`, `lat` and `lng`. None has a street address, locality, area or postal code. We display the city and disclose the missing data. No geocoder is called. Reverse lookup could associate synthetic coordinates with unrelated real businesses and expose unnecessary data. Untrusted restaurant descriptions stay outside the location and menu projections.

Members supply address, city and numeric coordinates. **Use my current location** is opt-in, and manual coordinates remain available on denial. Changing city clears the old pin. Updating the address text alone cannot move the pin. Saving refreshes active catalogue reads, discards inactive cached menus and invalidates prior approvals. Old recommendation cards hide stale timing and distance when the saved profile version changes. The original conversation text remains historical. The official city-only evaluator uses its existing explicitly approximate restaurant-coordinate mean.

The server reuses `travel`. For latitudes φ and longitudes λ in radians, `a = sin²(Δφ/2) + cos(φ₁) cos(φ₂) sin²(Δλ/2)`. Kilometres are `2 × 6371 × asin(√min(1,a))`. Missing, non-finite or out-of-range points fail with `LOCATION_REQUIRED`. Stored coordinates and profile inputs also have range checks. The response rounds the distance to three decimals. The UI shows metres below one kilometre and otherwise one decimal kilometre. This is approximate straight-line distance.

Travel minutes use the unrounded distance and `ceil(km × 60 / speed)` with default speed 20 km/h. The API adds preparation time. Each restaurant displays the shortest matching ETA and lowest matching unit price independently. Empty filtered menus keep distance and have no ETA. Closed venues disable additions. The cart retains maximum prep plus one trip. There is no browser ETA formula.

The [API proposal](API_CONTRACT.md) adds optional `sort=distance` before pagination with ID tie-breaking and menu-level `distance_km` and `eta_minutes`. Existing search examples already contain distance. The [chat event](CHAT_API.md) now supplies city, approximate-origin flag and profile version alongside trusted dish fields. Official auth, evaluator contract, eight MCP names, approval rules and original database records are preserved.

## Browser evidence

Local Chrome, real FastAPI, Supabase, MCP and Groq. All screenshots are of the running development app with synthetic member data. Click the linked captures to inspect the originals.

| View | Evidence and comparison |
| --- | --- |
| Discover | [Previous](screenshots/phase-5b/07-discover.png) and [updated](screenshots/phase-5c/discover.png). Representative venue imagery replaces dish covers. [Card detail](screenshots/phase-5c/restaurant-card.png) shows city, distance, price, rating, status, timing and count. |
| Menu | [Previous example](screenshots/phase-5b/08-menu.png) and [Green Cafe 77 in Pune](screenshots/phase-5c/menu.png). The earlier screenshot used R001. R077 now has a venue header, hours and street-address availability. |
| Corrected dishes | [D1901 Vada Pav](screenshots/phase-5c/vada-pav.png), [D1902 Chicken Kathi Roll](screenshots/phase-5c/chicken-kathi-roll.png), [D1903 Bhel Puri](screenshots/phase-5c/bhel-puri.png) and [D1905 Dabeli](screenshots/phase-5c/dabeli.png) |
| Purchase surfaces | [Shared cart](screenshots/phase-5c/cart.png) and [Genie suggestion](screenshots/phase-5c/genie.png). The cart initially shows the restaurant ID during the name lookup. |
| Mobile | [Discover](screenshots/phase-5c/mobile-discover.png) and [menu](screenshots/phase-5c/mobile-menu.png) at 360 px |

The new header and filters use a maximum 1,440 px content width. The previous desktop cap was 1,190 px. The 12-item discovery page works with both three and four columns. The following are actual CSS pixel readings for both grids at normal Chrome zoom. The automated check observed no horizontal page overflow at these widths.

| Viewport | Content width | Columns |
| ---: | ---: | ---: |
| 360 | 331 | 1 |
| 768 | 722 | 2 |
| 1024 | 963 | 3 |
| 1280 | 1203 | 3 |
| 1440 | 1354 | 4 |
| 1920 | 1440 | 4 |

For Pune pin 18.52040, 73.85670, R077 was 5.692 km away, displayed as 5.7 km. D1901 had 15 minutes of preparation and 18 minutes of travel. Changing the synthetic pin to 18.51363, 73.91021 moved R077 to first place at 0 m. The authenticated Genie response showed D1901 for ₹143, 15 minutes, the correct cover and Vada Pav image, and gluten and peanut tags. No geolocation was requested.

## Automated verification

| Check | Measured result |
| --- | --- |
| Pytest including original 102 tests | 111 passed in 50.44 seconds on temporary PostgreSQL with UTC connections |
| Vitest including original 26 tests | 33 passed across three files in 3.62 seconds. Full dataset audit ran |
| TypeScript and ESLint | Passed |
| Production build | Passed in 783 ms. 2,309 modules, 91 output files, 3,051,522 bytes including public assets. Entry JS 310.33 kB or 99.80 kB gzip |
| Existing two Playwright tests | Both passed in 4.8 minutes together. Real recommendation, cart editing, diet, allergen and budget denials, preview, normal and extra approval, status progression, cancellation, reload and mobile invalidation |
| New Pune Playwright test | Passed in 51.4 seconds in a separate run. Six widths on both pages, cover consistency, 25 R077 dishes, four image checks, cart add and clear, delivery pin change, real chat and logout |

The initial isolated database used the machine time zone. Two existing MCP assertions failed and 109 tests passed. A challenge expiry showed the same instant as UTC with a different offset. With UTC set on the test connection both tests passed unchanged. The first Pune browser attempt stalled after the cart captures. It was stopped. The successful run explicitly creates a fresh chat and bounds the stream wait. The original broad test also passed its first-turn flow. The exact cause of the stalled attempt remains uncertain.

The live tests created development accounts and used provider quota. The standard and high-value orders in the existing test were simulated. The high-value one was cancelled. The Pune workflow added and cleared an item. No development records were deleted. The separate test database was stopped and removed. No public deployment or Git publication was performed for Phase 5C.

## Files

- Server changes are in `backend/app/guardrails/commerce.py`, `schemas/commerce.py`, `services/catalogue.py`, `mcp/schemas.py` and `agent/engine.py` under the same package. New tests are in `backend/tests/test_distance.py`.
- Web changes are in `frontend/src/imagery.ts`, `ui.tsx`, `Catalogue.tsx`, `Account.tsx`, `Chat.tsx`, `Orders.tsx`, `Shell.tsx`, `api.ts`, `types.ts` and `workspace.css`. Existing preview and receipt consumers reuse the shared Lines renderer.
- New web tests are `frontend/tests/imagery.test.tsx` and `frontend/tests/browser/catalogue.spec.ts`. Updated `components.test.tsx` and `browser/live.spec.ts` under the same test tree. The default browser runs save captures under ignored scratch storage to preserve historical evidence.
- New documents and images are linked above. Updated README, plan, requirements checklist, API and chat contracts, MCP tool documentation and schema snapshot, frontend architecture, design system and user guide.

## Start and test

Run from the repository root in Windows PowerShell. Use the existing private backend settings, seeded database and migration `0003_chat`. Skip a server command if it is already running.

```powershell
Set-Location 'D:\Projects1\twiggy-genie\twiggy-genie'
$py = '.\backend\.venv\Scripts\python.exe'
& $py -X utf8 scripts\inspect_dataset.py
if ($LASTEXITCODE -ne 0) { throw 'Check the official dataset before proceeding' }
& $py -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --no-access-log
```

In the second window use the existing installed packages. For a clean installation run `npm.cmd ci` before starting Vite.

```powershell
Set-Location 'D:\Projects1\twiggy-genie\twiggy-genie\frontend'
npm.cmd run dev
```

Check http://127.0.0.1:8000/ready and open http://localhost:5173. In a third window, run the regression commands. Supply a separate private test database URL for a disposable local PostgreSQL instance. For the UTC connection used here the URL option is `options=-c%20timezone%3DUTC`. No test password is saved in the repo.

```powershell
Set-Location 'D:\Projects1\twiggy-genie\twiggy-genie'
Invoke-RestMethod http://127.0.0.1:8000/ready
if (-not $env:TEST_DATABASE_URL) { throw 'Set a separate TEST_DATABASE_URL in this shell' }
& .\backend\.venv\Scripts\python.exe -m pytest backend/tests -q -ra --tb=short
Set-Location frontend
npm.cmd run typecheck
npm.cmd run lint
npm.cmd test
npm.cmd run build
```

Only run the following from `frontend` against development with local Chrome installed. It creates accounts and simulated orders. The second command sequence refreshes the 11 Phase 5C images.

```powershell
$env:TWIGGY_SIMULATE = '1'
npm.cmd run e2e -- live.spec.ts guardrails.spec.ts
$env:TWIGGY_CAPTURE = '1'
npm.cmd run e2e -- catalogue.spec.ts
Remove-Item Env:\TWIGGY_CAPTURE
Remove-Item Env:\TWIGGY_SIMULATE
```

## Limits and Phase 6A

No current blocker for evaluations. The provider and remote database remain network-dependent. Physical devices, permission prompts, Inspector interaction and provider outages remain personal checks. No official M6 run or bonus work was attempted. Next, run a repeatable evaluation on at least 25 official intents, preferably all 40. Record first attempts and retries separately, verify persisted outcomes and guardrails, and report tool calls, latency, usage and costs only where supported.
