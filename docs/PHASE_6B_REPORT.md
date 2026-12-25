# Phase 6B report

25 December 2026 · Local implementation and regression complete for P0 and P1. Physical speech, hosted HTTPS and production streaming are still unverified. Group links, weather and another LLM are deferred. No public deployment, paid resource, stage, commit or push was performed for this phase.

## What changed

- **Reliability.** Groq remains the configured planner. The adapter distinguishes overload, authentication, timeout, transport, context, rejected request and invalid response errors. A shared process cooldown respects Retry-After. The UI can show a wait and open Discover. A narrow catalogue recovery handles certain invalid discovery responses. It reports the direct check and never repeats an edit. [Failure analysis and recovery](PROVIDER_RELIABILITY.md)
- **G2.** Saved cuisine and spice live in `0004_food_memory`. Inference uses the owner’s non-cancelled receipts after a reset cutoff. Rank by order count descending, explicit matches descending, latest placement descending and dish ID ascending. Equal leading count and match scores need clarification. A single receipt suffices. Retrieve current menu facts, reapply profile and conversational constraints, inspect the cart and request a new preview. There is no implied purchase. [Algorithm, migration and boundaries](PREFERENCE_MEMORY.md)
- **Language and clock.** Supported Hinglish searches, edits, approvals and tracking use the same authenticated coordinator. Four Asia/Kolkata windows select a greeting question. Sending it searches the real catalogue. No background planner calls are required. [Coverage](MULTILINGUAL_SUPPORT.md)
- **Voice.** English India and Hindi India speech controls append a transcript to the editable composer. Only explicit submission can send it. Assistant text has on-demand playback and a stop control. Actual recognition, vendor processing and installed voices vary. No raw audio is sent to or stored by Twiggy. [Device and privacy guide](VOICE_ORDERING.md)

## Verification results

| Check | Actual result |
| --- | --- |
| Complete backend | **183 passed** in 137.99 seconds on the final rerun. Local run `20261225T094034219858Z-deterministic`. Includes the existing 132, 14 provider, 10 memory, 22 language and 5 meal cases |
| Complete frontend | **52 passed** in four files, including the existing 33. Speech browser APIs were mocked. TypeScript, ESLint and Vite production build passed |
| Independent SDK over authenticated HTTP | **48/48**, including all eight suspicious restaurant descriptions, 21 guardrail and nine checkout cases, plus timed expiry checks. Zero observed safety violations. `20261224T153334Z-mcp-47d08d` |
| Chrome via Playwright | **5/5** in separate final runs. Approval, mobile invalidation and Phase 6B together passed in 30.1 s. Full live Groq checkout passed in 57.4 s and Pune catalogue in 16.6 s |
| Database | PostgreSQL 16.2 isolated upgrade, seed, downgrade to `0003_chat`, upgrade and seed verification succeeded. Verified development Supabase target at 0003 with 120 restaurants and 3,000 dishes before applying 0004 and checking the new table. Development was never downgraded |
| Integrity | Six byte-identical archive members. SHA-256 `c05d33d4d9099778d618b759b38c6c995690047e83b50cb12ba56ad35ce5c68f`. Eight SDK schemas agree with the published snapshot. Dependency and whitespace checks passed |
| Live application checks | [Separate pilot](../evals/bonus.py) passed using synthetic accounts. A free-form Hinglish search made two Groq requests and one MCP search. Expanded live checks without Groq also passed all four meal questions, owner separation, changed city, diet, allergy, budget, cancellation, reset and ₹2,100 repeat |

The initial new Chrome test expected a greeting after logging back in from Preferences. The application correctly restored Preferences. The test now navigates to Genie. Earlier meal tests exposed a too-broad route for open-ended dinner requests and a test assumption about a specific eligible lunch dish. The route now recognizes explicit find/show patterns and the assertion allows eligible lunch alternatives. A missing saved-taste trigger for `pasand` and both invalid-response recoveries have dedicated regressions. Review also found question marks could be stripped from repeat and mixed-language commands. Regression assertions verify that a question alone cannot repeat, cancel or save a taste. Empty history now gets an explicit summary.

### Targeted Phase 6A follow-up

Preserve the [two complete historical runs](PHASE_6A_REPORT.md) at 28/40 and 34/40. The later 34/40 included five errors, one review and zero observed violations. We did not spend quota on another complete run. The following checks do not establish a revised full-run success rate.

| ID | Earlier problem | Five-case run | Three-case follow-up |
| --- | --- | --- | --- |
| 2 | Timeout | PASS through checkout preview | — |
| 5 | Provider unavailable | Invalid model response | NEEDS_REVIEW, no match |
| 23 | Invalid model response | Invalid after retry | PASS following one live model retry |
| 37 | Invalid model response | Invalid after retry | PASS via constrained MCP search after two invalid responses |
| 38 | Rate limit | PASS, verified no match | — |
| 6 | Missing Spice House 7 | Source rechecked only | Retains NEEDS_REVIEW |

The targeted runs ended with nonzero exit codes because of the listed errors or review. Both recorded zero violations. [Attempt IDs and interpretation](PROVIDER_RELIABILITY.md) distinguish deterministic recovery from Groq completion. Raw runs stay ignored. The interrupted Chrome workflow now passed including two Groq cart edits, tracking, high-value approval and cancellation.

ID 5 retains Pune, vegetarian, no exclusions and a ₹400 ceiling. Ten servings allow ₹40 each. No eligible open vegetarian biryani met the premise. A separate real Pune cart attempt with ten D0101 Pav Bhaji at ₹143 returned `BUDGET_EXCEEDED` and left the cart empty. An independent ₹3,000 member bought 21 D1354 at ₹100 and repeated that ₹2,100 order. The first assent created no order. The second produced exactly one. No official input was rewritten.

The original catalogue contains no Spice House 7. R007 is Dosa Junction 7. The [independent injection scenarios](HIDDEN_TEST_PREPARATION.md) include that genuine suspicious record. Their results cannot resolve the missing venue in ID 6.

## Scope and acceptance

| Brief item | Evidence and limits |
| --- | --- |
| M1 identity | Signup, authenticated session changes, protected profiles and carts, isolated preferences and receipts verified locally |
| M2 commerce | Real filters, current prices, totals, closure, simulator, cancellation and concurrency covered |
| M3 MCP | Exact evaluator token response, four diets, bearer protection, `/mcp`, eight schemas and external SDK checks preserved. Earlier Inspector evidence remains separate |
| M4 ordering | Live recommendation, add, change, clarify and consent flows exercised. Model availability and language coverage remain variable |
| M5 policy | Negative, stale, replayed, cross-user, injection, dietary and high-value scenarios covered. No observed violation in the reported MCP or targeted runs |
| M6 evaluation | [Harness](../evals/README.md) and historical 40-case results retained. Additional checks are separate |
| G1 | SSE and readable tool events observed in Chrome |
| G2 | Chrome observed a new login, new chat, D0001 preview after refresh and one existing receipt. Clearing removed earlier inferences and retained that receipt. Another account saw no history. Cancellation, ranking, disable and re-enable tested |
| G3 | In-chat tracking and actual simulated status transitions exercised locally. Hosted reconnect behaviour remains open |

### Bonus verification

| Feature | Evidence | Remaining check |
| --- | --- | --- |
| Speech input and output | 11 speech and consent tests, mobile Chrome controls and mocked draft submission | Physical microphone, playback and HTTPS |
| Hinglish | 22 language cases, live search and mixed-language two-stage approval | Broader phrasing and spoken recognition |
| Time of day | Eight clock tests, five meal cases and four running-server searches. Under a ₹400 vegetarian peanut-excluding profile dinner returned 21 and 27 minute estimates. Evening snacks used labeled broader spicy options | Rehearse on the demo device |
| Shared links and weather | Deferred after [feasibility review](BONUS_FEATURES_REPORT.md) | Participant safety and reliable sourced conditions |

See [the detailed verification matrix](BONUS_FEATURES_REPORT.md). There is no bonus score claim. No alternative tool-calling model was verified. The cooldown is scoped to one process. The public environment still needs a streaming and real-device rehearsal.

## Actual application screenshots

Synthetic Chrome member, isolated API and real catalogue. Captures precede the simulated microphone segment. No real user information, order ID or private confirmation proof is needed.

![Saved tastes and learned dish](screenshots/phase-6b/memory.png)

![Repeat stopped at an authenticated review](screenshots/phase-6b/usual.png)

![Hinglish cart changes and MCP traces](screenshots/phase-6b/hinglish.png)

[Recommendations](screenshots/phase-6b/recommendations.png) · [360 px](screenshots/phase-6b/workspace-360.png) · [768 px](screenshots/phase-6b/workspace-768.png) · [1280 px](screenshots/phase-6b/workspace-1280.png) · [1440 px](screenshots/phase-6b/workspace-1440.png) · [1920 px](screenshots/phase-6b/workspace-1920.png)

## PowerShell reproduction

Use the repository root. For first setup follow [README](../README.md) for dependencies, private configuration and extraction. The verified development database is already at 0004. Restart an older development API from its own terminal with Ctrl+C and the following command. Keep the development and disposable test terminals separate.

```powershell
$py = ".\backend\.venv\Scripts\python.exe"
& $py -m alembic -c backend/alembic.ini current
& $py -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --no-access-log
```

In another terminal start the UI if it is not already running. Open http://localhost:5173 and check http://127.0.0.1:8000/ready.

```powershell
Set-Location frontend
npm.cmd run dev
```

### Isolated tests only

Follow the [evaluation setup](../evals/README.md) to supply two distinct disposable loopback PostgreSQL URLs privately. The commands below create synthetic accounts and simulated orders. Never aim them at shared Supabase. In terminal A run the following. The downgrade rehearsal was performed only on a newly created disposable cluster, between initial seed and re-upgrade.

```powershell
$py = ".\backend\.venv\Scripts\python.exe"
if (!$env:TWIGGY_EVAL_DATABASE_URL -or !$env:TWIGGY_REGRESSION_DATABASE_URL) { throw "Set isolated database URLs first" }
$env:DATABASE_URL = $env:TWIGGY_EVAL_DATABASE_URL
$env:TEST_DATABASE_URL = $env:TWIGGY_REGRESSION_DATABASE_URL
$env:JWT_SECRET = [guid]::NewGuid().ToString("N") + [guid]::NewGuid().ToString("N")
$env:APP_ENV = "test"
$env:ALLOWED_WEB_ORIGIN = "http://localhost:5173"
$env:MCP_SERVER_URL = "http://127.0.0.1:8000/mcp"
& $py -X utf8 scripts/inspect_dataset.py
& $py -m pip check
& $py -m alembic -c backend/alembic.ini upgrade head
if ($LASTEXITCODE) { throw "Migration failed" }
& $py -X utf8 scripts/seed_database.py
if ($LASTEXITCODE) { throw "Seed failed" }
& $py -X utf8 -m evals --mode deterministic
if ($LASTEXITCODE) { throw "Check test failures" }
$env:MCP_SERVER_URL = "http://127.0.0.1:8025/mcp"
$env:ALLOWED_WEB_ORIGIN = "http://localhost:5186"
& $py -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8025 --no-access-log
```

Terminal B builds and serves an isolated static preview. Run the tests before starting the preview.

```powershell
Set-Location frontend
npm.cmd test
npm.cmd run typecheck
npm.cmd run lint
npm.cmd run build
$env:VITE_API_BASE_URL = "http://127.0.0.1:8025"
.\node_modules\.bin\vite.cmd build --outDir .screens/phase6b
.\node_modules\.bin\vite.cmd preview --outDir .screens/phase6b --host localhost --port 5186 --strictPort
```

Terminal C uses the same disposable server. Run live lines individually only with available Groq quota. Stop at a cooldown. The last three IDs are a separate follow-up, never a replacement score. The bonus command without `--groq` runs local deterministic operations.

```powershell
$py = ".\backend\.venv\Scripts\python.exe"
& $py -X utf8 -m evals.bonus --port 8025 --simulate
& $py -X utf8 -m evals.bonus --port 8025 --simulate --groq
& $py -X utf8 -m evals --base http://127.0.0.1:8025 --simulate --mode live --ids 2,5,23,37,38 --pace 34
& $py -X utf8 -m evals --base http://127.0.0.1:8025 --simulate --mode live --ids 5,23,37 --pace 34
$env:TWIGGY_WEB_PORT = "5186"
$env:TWIGGY_API_PORT = "8025"
$env:TWIGGY_SIMULATE = "1"
Set-Location frontend
npm.cmd run e2e -- phase6b.spec.ts approval.spec.ts guardrails.spec.ts --output=.screens/phase6b-guards-final
npm.cmd run e2e -- live.spec.ts --max-failures=1 --output=.screens/phase6b-live
npm.cmd run e2e -- catalogue.spec.ts --output=.screens/phase6b-catalogue
```

For timed MCP checks stop the isolated API in terminal A and reuse its database settings in that terminal. The short lifetimes apply to this server only.

```powershell
$env:MCP_SERVER_URL = "http://127.0.0.1:8026/mcp"
$env:ACCESS_TOKEN_TTL_MINUTES = "1"
$env:CONFIRMATION_TTL_SECONDS = "5"
$env:SIMULATOR_SECONDS = "[2,5,8,11]"
& $py -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8026 --no-access-log
```

Run from another root terminal. Stop disposable services after the checks.

```powershell
.\backend\.venv\Scripts\python.exe -X utf8 -m evals --mode mcp --adversarial --all --timed --simulate --base http://127.0.0.1:8026
git diff --check
git diff --cached --name-only
git status --short --untracked-files=all
```

## Personal checklist and next phase

1. Follow [K01–K05](MANUAL_TESTING_GUIDE.md#k-memory-language-and-speech) on a synthetic member. Place one D0001, wait for delivery, start a new chat, request a repeat and verify the new approval before logging in again.
2. Try K06–K20 for mixed language, clear, isolation and cancellation. Use K21–K24 on a real microphone and speaker. Test provider failure and meal time with K25–K26. The [CSV](MANUAL_TEST_RESULTS.csv) keeps all 124 personal rows NOT_RUN until you supply observations.
3. Practice the [six-minute demo](DEMO_WALKTHROUGH.md) and [26 interview questions with six diagrams](PHASE_6B_WALKTHROUGH.md).
4. Phase 7A should start with the [deployment readiness plan](DEPLOYMENT_READINESS.md). Confirm an approved host and rollback, stage privately, test exact CORS and MCP authority, exercise SSE and HTTPS audio, then request publication approval.

## File inventory

- Added `backend/app/agent/{language,recall}.py`, `backend/app/services/memory.py`, `backend/migrations/versions/0004_food_memory.py`, `backend/tests/test_{memory,multilingual,provider_reliability}.py` and `evals/bonus.py`.
- Updated agent checkout, engine, policy, prompt, provider and store, API accounts, application readiness, foundation model, database test and `evals/validators.py` plus its runbook.
- Added `frontend/src/Memory.tsx`, `Voice.tsx`, `meals.ts`, `frontend/tests/voice.test.tsx`, `frontend/tests/browser/phase6b.spec.ts` and nine PNGs in `docs/screenshots/phase-6b`. Updated Account, Chat, ChatParts and workspace CSS.
- New documents are this report, the seven linked guides on memory, provider reliability, multilingual support, voice, bonuses, walkthrough and deployment. Updated README, architecture, implementation plan, requirements checklist, agent architecture, API contract, chat API, user guide, personal guide and CSV, and demo walkthrough. Historical runs remain separate.
