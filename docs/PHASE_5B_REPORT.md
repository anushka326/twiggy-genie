# Phase 5B frontend and integration report

23 December 2026 · Windows · local development

**The browser application is implemented.** It uses the existing development backend, real catalogue, Groq and the same authenticated MCP server as external clients. Purchases are simulations. See the [browser test record and screenshots](BROWSER_TEST_REPORT.md) for actual coverage and failures. The [technical walkthrough](FRONTEND_ARCHITECTURE.md) contains six diagrams.

## What's in the workspace

| Change | Files and responsibilities |
| --- | --- |
| Web project | `frontend/package.json`, `package-lock.json`, `tsconfig.json`, `vite.config.ts`, `eslint.config.js`, `playwright.config.ts`, `index.html`, `.env.example` and `vercel.json` |
| Browser session and transport | `frontend/src/main.tsx`, `types.ts`, `api.ts` and `state.ts` |
| Screens and reusable controls | `frontend/src/Landing.tsx`, `Account.tsx`, `Shell.tsx`, `Chat.tsx`, `ChatParts.tsx`, `Catalogue.tsx`, `Orders.tsx`, `Hub.tsx` and `ui.tsx` |
| Presentation | `frontend/src/styles.css`, `brand.css`, `workspace.css`, `frontend/public/genie.svg` and ten optimized files under `frontend/public/food/` |
| Test suite | `frontend/tests/setup.ts`, `components.test.tsx`, `contracts.test.ts`, `browser/live.spec.ts` and `browser/guardrails.spec.ts` |
| Small backend adaptations | `backend/app/application.py` permits DELETE preflight on configured origins. `backend/app/agent/checkout.py` includes the current profile version in public prompts so restored checkouts can detect a preference change |
| Existing project records | `.gitignore`, `README.md`, `ARCHITECTURE.md`, `IMPLEMENTATION_PLAN.md`, `REQUIREMENTS_CHECKLIST.md`, `docs/API_CONTRACT.md`, `docs/CHAT_API.md`, `docs/SECURITY_DESIGN.md` and `docs/FRONTEND_INTEGRATION.md` |
| New records | This report, [frontend architecture](FRONTEND_ARCHITECTURE.md), [design system and asset prompts](UI_DESIGN_SYSTEM.md), [user guide](USER_GUIDE.md), [browser report](BROWSER_TEST_REPORT.md) and [sanitized captures](screenshots/phase-5b/) |

The working tree already contained unstaged Phase 5A changes. They were preserved. No migration was needed in this phase. The backend still uses `0003_chat`. No dataset records or private environment values were changed.

## Stack and design

The installed tools are Node.js 26.2.0 and npm 11.13.0. Exact direct versions and the complete dependency graph are recorded in [package.json](../frontend/package.json) and [the lockfile](../frontend/package-lock.json).

| Purpose | Versions |
| --- | --- |
| UI and routing | React and React DOM 19.3.1, React Router DOM 7.18.8, Lucide React 1.96.0 |
| Server state | TanStack React Query 5.108.9 and native Fetch |
| Styling | Tailwind CSS and Vite integration 4.3.5, Fontsource Plus Jakarta Sans Variable and DM Serif Display 5.3.1 |
| Build | Vite 8.4.5, React plugin 6.4.0 and TypeScript 5.9.3 |
| Quality | ESLint 10.17.0, `@eslint/js` 10.0.1, TypeScript ESLint 8.77.0, React Hooks plugin 7.1.1 and Prettier 3.10.3 |
| Testing | Playwright Test 1.66.1, Vitest 4.1.12, jsdom 27.4.0, React Testing Library 16.3.3 and jest-dom 6.9.1 |

The initial test dependency selection produced a peer conflict. Pinning jest-dom 6 with Vitest 4 resolved it. The deprecated ESLint 9 installation was upgraded to 10. Local WebP exports used temporary Sharp tooling. The app does not depend on it. The original bowl logo, locally bundled type, warm surfaces and high-contrast controls share one design language. Native dialogs provide keyboard behavior. CSS handles responsive layout and reduced motion.

## Product walkthrough

- **Explore.** The public landing page, two-step signup, login and MCP Developer Hub introduce the simulated service. The hub derives the endpoint from the configured API origin, documents all eight functions, shows placeholder authorization and distinguishes previous Inspector and SDK verification from commercial-client support.
- **Set preferences.** The profile editor uses the existing location, four diets, seven exclusion tags and budget fields. Manual coordinates are supported. Browser location requires an explicit click. A member bearer stays in tab-scoped session storage for reload and is cleared on logout or 401. There is no token refresh route.
- **Converse.** Create, open, page through and rename saved conversations. A typed Fetch reader parses authenticated POST SSE, verifies event order and chat identity and renders actual text deltas. Expand a trace to inspect allowed arguments, duration, status and summarized results. Cards use returned IDs, prices, dietary fields, ratings and estimates. Data is rendered as text.
- **Browse.** Discover supports filters, sorting and bounded pages. Menus display distinct IDs and quantities. City comes from the profile. The API remains authoritative over stored restrictions. Images are original category illustrations.
- **Synchronize.** Genie actions go through chat and authenticated MCP. Deliberate standalone menu and cart controls use existing REST operations. Both share the Commerce cart. The app updates its query cache from server responses and rechecks after mutations, on focus, periodically and on manual refresh. A denied edit leaves the prior confirmed state visible.
- **Check out.** Review requests a real chat preview. The client matches the saved stage, current prompt, cart, amount, profile version and expiry before attaching `reply_to_prompt_id`. A new event is created only for a new user decision. Above ₹2,000 the first approval obtains another question. The second action uses its own public prompt. Private proofs stay server-side. The backend enforces authorization even for non-browser clients.
- **Track.** The in-chat card subscribes to status events. Order details use bounded polling. Cancellation is available only while the returned order allows it and requires a separate confirmation. History supports pagination and a local filter on the current page. See [all routes and component relationships](FRONTEND_ARCHITECTURE.md).

## Verification

| Check | Result |
| --- | --- |
| Backend | 102 passed in 62.42 seconds on temporary loopback PostgreSQL 16.2. Zero failures or skips |
| Deterministic frontend | 26 passed in 7.53 seconds across two files. Test-only fixtures and mock network responses |
| TypeScript, ESLint, build | Passed. The measured production build transformed 2,308 modules in 3.46 seconds |
| Live browser | Passed in two separate Chrome runs. Main flow 5.3 minutes, mobile safety 1.5 minutes. See [evidence](BROWSER_TEST_REPORT.md) |
| Asset scan | No configured database URL, Groq key, JWT secret or local development API URL found in compiled JS, CSS or HTML |

The production build contained 28 files totaling **1,218,849 bytes**, including 713,322 bytes of WebP photography. Ten JavaScript files totaled 368,585 bytes, or 122,164 bytes when individually compressed with Node gzip. The entry JavaScript was 307.41 kB and Vite reported 98.73 kB gzip. CSS was 32,360 bytes. The build directory includes lazy routes and font variants. This total is different from the bytes transferred on first visit. No Lighthouse score was measured.

## Start and verify in Windows PowerShell

From the repository root, use the existing private backend settings and seeded database. Follow the [README](../README.md) for initial setup. Keep `ALLOWED_WEB_ORIGIN=http://localhost:5173` and the private Groq key in the backend configuration. Skip any server command already running.

```powershell
$py = ".\backend\.venv\Scripts\python.exe"
& $py -X utf8 scripts\inspect_dataset.py
& $py -m alembic -c backend/alembic.ini upgrade head
& $py -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --no-access-log
```

In a second window from the root use the locked packages.

```powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev
```

Open [Twiggy Genie](http://localhost:5173). Run the following in a third window for verification. Use an isolated local PostgreSQL `TEST_DATABASE_URL` configured privately for Pytest. Tests use separate rollback-only schemas.

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:8000/ready
& .\backend\.venv\Scripts\python.exe -m pytest backend/tests -q -ra --tb=short
Set-Location frontend
npm.cmd run typecheck
npm.cmd run lint
npm.cmd test
npm.cmd run build
$env:TWIGGY_SIMULATE = "1"
npm.cmd run e2e
Remove-Item Env:\TWIGGY_SIMULATE
```

The opt-in test uses installed Chrome on this local setup. It creates synthetic member records, consumes real provider quota, places simulated orders and refreshes the sanitized captures. Keep it pointed at development only. No real payment is made.

## Status and limits

M1, M2 and M3 retain their backend regressions. Normal member accounts, Commerce and authenticated MCP are integrated locally. M4 and M5 have browser evidence for conversational edits, approvals and refusals. M6 remains pending. G1 exposes streamed replies and real expandable traces. G2 is partial and supports the existing same-conversation receipt suggestion. G3 has a live subscription and a server-driven tracking view. Bonus features and hosting remain outside Phase 5B.

Provider responses can still fail or arrive as one delta. Remote database latency affects perceived speed. Unusual language, unsupported ingredients, physical-device keyboards, screen readers, non-Chromium browsers and production infrastructure need further testing. Session storage remains accessible to scripts on the web origin. No real medical assurances are possible from catalogue tags. The app has no cross-chat preference learner. The web hub is a connection guide. No commercial AI desktop client was newly verified.

For an approved future deployment, use `frontend` as the project root, `npm run build`, `dist`, the supplied SPA rewrite and a distinct HTTPS `VITE_API_BASE_URL`. Configure explicit backend origins and MCP hosts. The client does not contain server credentials. No public deployment was made.

**Next step** — Phase 6 should measure at least 25 official intents, ideally all 40, through the real agent and MCP. Record first attempts, failures, safety outcomes, tool calls, latency, usage and verified costs where available. Keep simulated approvals distinct. Revisit bonus features only after mandatory scoring and regressions.
