# Twiggy Genie

Order food through any MCP-capable AI assistant or Genie's web chat — safely, deterministically, and under strict user guardrails. Built for **AccioJob India AI Open 2026, Round 2 — AI Engineer (Build)**.

## Live Production Deployment

| Service | Public URL | Status |
| --- | --- | --- |
| **Web App (Vercel Hobby)** | https://twiggy-genie-gules-phi.vercel.app | Live |
| **Backend API (Render Free)** | https://twiggy-genie-api-pt6w.onrender.com | Live (`GET /health`, `GET /ready`, `GET /docs`) |
| **Public MCP Endpoint (Streamable HTTP)** | https://twiggy-genie-api-pt6w.onrender.com/mcp | Live (`Authorization: Bearer <token>`) |
| **Evaluator Token Endpoint** | `POST https://twiggy-genie-api-pt6w.onrender.com/api/eval/token` | Live (returns `{"token": "..."}`) |

> **Demo payment & simulated delivery:** No real payment gateway, bank account, or restaurant delivery integration exists. Checkout explicitly displays **"Demo payment — no real money will be deducted."** Orders progress through a restart-safe database simulator (`PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`).
>
> **Free-tier hosting notes:** Render Free spins down after 15 minutes of inactivity (~50–60 s cold start on the first request). Supabase Free pauses after 7 days of inactivity. Warm up `GET /health` before live evaluation demos.

## Overview & Architecture

Twiggy Genie solves safe AI food ordering by keeping business rules, ownership checks, dietary/allergen filters, budget enforcement, and two-step confirmation checks **in code and PostgreSQL transactions** rather than relying on LLM prompts alone.

```text
React / Vite SPA (Vercel) ──HTTPS / SSE──► FastAPI + Genie Agent (Render, 1 worker)
                                                 │                     │
External AI / MCP Client ──Streamable HTTP──► /mcp (8 official tools) │ Groq Cloud
                                                 ▼                     │ (openai/gpt-oss-120b)
                                      Services & Guardrails ◄──────────┘
                                                 ▼
                               Supabase PostgreSQL (schema: twiggy, head: 0004_food_memory)
```

### Key Implemented Features

- **Accounts & profiles (`M1`):** Argon2id signup/login, HS256 JWTs, per-user isolation, saved city/coordinates, diet (`veg`, `jain`, `eggetarian`, `nonveg`), allergen exclusions, and default budget.
- **Commerce API (`M2`):** 120 official restaurants & 3,000 dishes across 6 Indian cities, straight-line distance + prep-time ETA, closed-restaurant blocking, single-restaurant shared cart, and restart-safe simulated order lifecycle (`PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`).
- **Remote MCP server (`M3`):** Authenticated stateless Streamable HTTP at `/mcp` exposing all 8 required tools with typed object input/output schemas.
- **Genie AI agent (`M4`):** Streaming SSE chat powered by Groq `openai/gpt-oss-120b` over the real MCP endpoint, visible tool-call traces, multi-turn cart edits, clarifying questions, and preview-then-approve checkout.
- **Code-level guardrails (`M5`):** Enforces diet, all 7 allergens, budgets, closed restaurants, prompt-injection stripping (`description` omitted from projections), unexpired single-use confirmation IDs, and a separate second approval strictly above ₹2,000.
- **Evaluations (`M6`):** Reproducible harness (`evals/`) — 34/40 (85%) internal full run preserved below, plus 48/48 independent MCP protocol & adversarial checks.
- **Additional features:** Order-specific live SSE tracking (`G3`), persistent preference memory (`G2`), Hinglish normalization and ordering, browser voice input/TTS controls (physical device check pending), time-of-day meal prompts, and one-shot browser location pin review with manual fallback.

### Eight Official MCP Tools

| Tool | Purpose |
| --- | --- |
| `search_restaurants` | Search open/matching restaurants in the user's city with dietary, spice, price, ETA, rating, and distance filters |
| `get_menu` | Retrieve eligible dishes and estimates for one restaurant (descriptions omitted) |
| `add_to_cart` | Add, set quantity, replace, remove, or clear cart items with strict guardrail checks |
| `view_cart` | Inspect current cart items, totals, ETA, and effective limits |
| `preview_order` | Return a 5-minute quote and private single-use `confirmation_id` |
| `place_order` | Requires valid `confirmation_id` and explicit `approval: "yes"`; issues a separate second challenge strictly above ₹2,000 |
| `track_order` | Retrieve status and history for an owned simulated order |
| `cancel_order` | Cancel an eligible (`PLACED` / `ACCEPTED`) owned order |

**Phase 7A / 7B / 9 verification:** [Hosted verification report](docs/HOSTED_VERIFICATION_REPORT.md) · [Phase 7B final evaluation](docs/PHASE_7B_FINAL_EVALUATION.md) · [Phase 8 final report](docs/PHASE_8_FINAL_REPORT.md) · [Phase 9 final report](docs/PHASE_9_FINAL_REPORT.md) · [Final submission checklist](docs/FINAL_SUBMISSION_CHECKLIST.md)

**Phase 5B** adds the React web app to Genie, Commerce and authenticated `/mcp`. Discover dishes, edit one shared cart, inspect real tool calls and approve simulated orders. See [the user guide](docs/USER_GUIDE.md), [Phase 5B report](docs/PHASE_5B_REPORT.md) and [browser evidence](docs/BROWSER_TEST_REPORT.md).

**Phase 5C** adds [dish-specific imagery](docs/DISH_IMAGE_INVENTORY.md), venue covers and nearest-first discovery using the saved delivery pin. See the [verification report](docs/PHASE_5C_REPORT.md), [manual tests](docs/MANUAL_TESTING_GUIDE.md), [personal results tracker](docs/MANUAL_TEST_RESULTS.csv) and [six-minute demo](docs/DEMO_WALKTHROUGH.md).

**Phase 6A** ran all 40 official examples. [Evaluation results](#evaluation-results) include the 85% internal success rate, five provider errors and one unresolved case.

**Phase 6B** adds [account memory](docs/PREFERENCE_MEMORY.md), [Hinglish and India-time suggestions](docs/MULTILINGUAL_SUPPORT.md), [voice controls](docs/VOICE_ORDERING.md) and [provider recovery](docs/PROVIDER_RELIABILITY.md). Try `Order my usual.` after a simulated purchase. Physical microphone, speaker, and GPS checks remain pending (`MANUAL_TEST_REQUIRED`). See [the results](docs/PHASE_6B_REPORT.md), [technical walkthrough](docs/PHASE_6B_WALKTHROUGH.md) and [deployment checklist](docs/DEPLOYMENT_READINESS.md).

![Twiggy Genie workspace](docs/screenshots/phase-6b/workspace-1440.png)

Start with the [client and Inspector walkthrough](docs/MCP_CLIENT_SETUP.md), [eight tools and diagrams](docs/MCP_TOOLS.md), [contract](docs/API_CONTRACT.md) and [Phase 4 report](docs/PHASE_4_REPORT.md). For Genie see the [walkthrough and seven diagrams](docs/AGENT_ARCHITECTURE.md), [chat API](docs/CHAT_API.md), [frontend guide](docs/FRONTEND_INTEGRATION.md) and [measured results](docs/PHASE_5A_REPORT.md).

**Location and checkout** · Review a one-time browser pin in Preferences or enter coordinates manually. Try `Show nearby restaurants.` for a current distance-sorted MCP search. Orders are simulated. No bank linking, charging or vendor transfer exists. [Personal walkthrough and payment audit](docs/LIVE_LOCATION_AND_PAYMENT_TESTING.md) · [Six Pune results](docs/PUNE_LOCATION_RESULTS.md)

## Run the web app on Windows

Start the backend below, then open a second PowerShell window at the repository root. This project was tested with Node.js 26.2.0 and npm 11.13.0.

```powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev
```

Open [the website](http://localhost:5173) and register a normal member. The default development API is `http://127.0.0.1:8000`. Keep `ALLOWED_WEB_ORIGIN=http://localhost:5173` on the backend. Only `VITE_API_BASE_URL` is public. Never copy the backend environment into the web app. See the [design system](docs/UI_DESIGN_SYSTEM.md), [six architecture diagrams](docs/FRONTEND_ARCHITECTURE.md) and [test commands](docs/PHASE_5B_REPORT.md).

## Run the backend on Windows

Use Python 3.12 and a PostgreSQL database. Run from the repository root. Skip virtual environment creation if it already exists. Keep an existing private `.env`.

```powershell
if (!(Test-Path backend/.venv)) { py -3.12 -m venv backend/.venv }
$py = ".\backend\.venv\Scripts\python.exe"
& $py -m pip install -r backend/requirements.txt
& $py -m pip check
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

Set `DATABASE_URL` and `JWT_SECRET` privately as described in the [Phase 2 report](docs/PHASE_2_REPORT.md). Have the official files in `data/raw/` using the inspection step below. Run these commands once for setup and repeat after new migrations. For live recommendations and edits set `GROQ_API_KEY` privately. Defaults in [.env.example](.env.example) select `openai/gpt-oss-120b` and `http://127.0.0.1:8000/mcp`. Use a separate local `TEST_DATABASE_URL` for Pytest.

```powershell
& $py -m alembic -c backend/alembic.ini upgrade head
& $py -X utf8 scripts/seed_database.py
& $py -m pytest backend/tests -q -ra
& $py -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --no-access-log
```

Open [Swagger UI](http://localhost:8000/docs), [health](http://localhost:8000/health) and [readiness](http://localhost:8000/ready). See the [PowerShell account walkthrough](docs/PHASE_2_REPORT.md) for signup and login. Never expose the database URI or JWT secret to the frontend.

### Upgrading a seeded workspace

Restart the API after migration. Preserve the private `.env`. The current head is `0004_food_memory`. An existing seeded database needs no reseed.

```powershell
$py = ".\backend\.venv\Scripts\python.exe"
& $py -m pip install -r backend/requirements.txt
& $py -m pip check
& $py -m alembic -c backend/alembic.ini upgrade head

& $py -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --no-access-log
```

Run `.\backend\.venv\Scripts\python.exe -X utf8 scripts\verify_mcp.py --simulate` in another terminal against a **development** server. This independent SDK client creates two evaluator users and one simulated order, races duplicate requests, then tracks and cancels the order. Scripted approval is test input. Pytest uses temporary PostgreSQL schemas with rollback. The earlier REST verification remains available in [Phase 3](docs/PHASE_3_REPORT.md).

### Try Genie locally

In another PowerShell window run the development exercise below. Each full run creates two new evaluator users, sends real Groq requests, makes simulated purchases and attempts cancellation. Allow several minutes with remote PostgreSQL. Keep credentials and run logs private.

```powershell
$py = ".\backend\.venv\Scripts\python.exe"
Invoke-RestMethod http://127.0.0.1:8000/ready
& $py -X utf8 scripts\verify_agent.py --simulate
```

For interactive use create a conversation at `POST /api/chat/conversations`, then POST messages to `/{cid}/messages` or `/{cid}/stream` under that path. Use a member bearer or a development evaluator bearer. Use a new event UUID per turn. Read the [preview and reply example](docs/CHAT_API.md) before approving. A second prompt above ₹2,000 always needs a separate user decision.

## Run the dataset inspection on Windows

Use Python 3.12 or later. Place the original [organizer ZIP](https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797832421911-twiggy_genie_v1.zip) from the [brief](PROBLEM_STATEMENT.md) in the repository root under its original name, `1797832421911-twiggy_genie_v1.zip`. Run these PowerShell commands from the root.

```powershell
python --version
python -X utf8 scripts/inspect_dataset.py --extract
```

The second command verifies the supplied version, copies only missing files to `data/raw/`, checks each byte and prints a JSON report. It refuses to overwrite conflicting files. For a read-only rerun and a smaller summary use

```powershell
$report = python -X utf8 scripts/inspect_dataset.py | ConvertFrom-Json
$report.verification
$report.restaurants.csv
$report.dishes.csv
$report.intents.expectation_counts
```

Both CSV tables match their JSON versions after typed parsing. The catalogue has **120 restaurants in six cities, 3,000 dishes and 40 intents**. Nine restaurants are closed, eight descriptions contain prompt injections and 430 dishes have a spice level of zero. The [dataset report](docs/DATASET_ANALYSIS.md) explains the discrepancies and classifies all 40 cases. Keep the ZIP and raw files out of Git pending redistribution permission.

## Design and repository map

External clients use the official MCP protocol over Streamable HTTP. REST and MCP call the same services, which enforce ownership and safety within PostgreSQL transactions. Genie uses that endpoint and streams verified replies and tool activity over authenticated SSE.

| Location | Purpose |
| --- | --- |
| [Official brief](PROBLEM_STATEMENT.md) and [checklist](REQUIREMENTS_CHECKLIST.md) | Requirements, acceptance tests, points and pending work |
| [Architecture](ARCHITECTURE.md) | System diagram, database design, ETA, simulator, agent and frontend |
| [API contract](docs/API_CONTRACT.md) and [security design](docs/SECURITY_DESIGN.md) | Official interface, proposed schemas, checkout and adversarial tests |
| [Implementation plan](IMPLEMENTATION_PLAN.md) | Phase 2 steps, daily targets through 27 December and evaluation method |
| [Contributor guidance](AGENTS.md) and [environment template](.env.example) | Workflow and future settings. No real credentials |
| `backend/app/` | `api`, `models`, `schemas`, `services`, `guardrails`, `mcp`, `agent` and `core` packages |
| `backend/tests/`, `frontend/`, `evals/` | Backend tests, React SPA and its tests, [live and independent evaluation harness](evals/README.md) |
| `scripts/`, `data/raw/`, `docs/` | Inspector, ignored local data and design references |

The backend packages live inside `app` to give them one import root and avoid shadowing the `mcp` SDK with a top-level package. Use the repository-root commands above.

## How to obtain a test token

Run this in PowerShell against either the **hosted production backend** (`https://twiggy-genie-api-pt6w.onrender.com`) or a local server (`http://127.0.0.1:8000`). Each request creates a fresh isolated user and keeps the token in memory.

```powershell
$base = 'https://twiggy-genie-api-pt6w.onrender.com'
$profile = @{
    diet = 'veg'
    allergens = @('peanut')
    city = 'Bengaluru'
    budget = 500
} | ConvertTo-Json
$auth = Invoke-RestMethod -Method Post -Uri "$base/api/eval/token" -ContentType 'application/json' -Body $profile
$headers = @{ Authorization = "Bearer $($auth.token)" }
Invoke-RestMethod -Uri "$base/api/auth/me" -Headers $headers
Invoke-RestMethod -Uri "$base/api/profile" -Headers $headers
```

Or with `curl` (Linux/macOS/Windows):

```sh
curl -sS -X POST https://twiggy-genie-api-pt6w.onrender.com/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
```

Choose **Streamable HTTP**, URL `https://twiggy-genie-api-pt6w.onrender.com/mcp` (or `http://localhost:8000/mcp` locally) and set `Authorization` privately to `Bearer <token>` using the returned value. The server also accepts a member's `access_token`. Use `tools/list` to discover `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order` and `cancel_order`. Invoke them with `tools/call`. Show the preview and wait for explicit approval. Above ₹2,000 show the total again and obtain a separate second approval. The [setup guide](docs/MCP_CLIENT_SETUP.md) covers Inspector and the [tool reference](docs/MCP_TOOLS.md) gives examples and schemas.

## Evaluation results

**Phase 6B regression** passed 183 backend tests, 52 frontend tests, five Chrome workflows and 48 independent MCP scenarios with zero observed violations. In [two targeted checks](docs/PROVIDER_RELIABILITY.md), IDs 2 and 38 passed the initial rerun, 23 and 37 passed a focused follow-up, and 5 required review. ID 37 used a direct filtered MCP search. These partial runs leave the Phase 6A full-run score below unchanged.

**M6 · 34 of 40 official examples passed (85%)** in our 24 December 2026 evaluation. This is an internal result. We attempted all 40 on one seeded local PostgreSQL database, with fresh evaluator accounts, actual chat SSE, Groq `openai/gpt-oss-120b` and authenticated MCP. The checker compared structured results with the original catalogue, saved approval prompt, cart and order history. Four feasible checkout requests reached a saved question. We withheld approval in this suite.

| Measure | Complete post-change run `20261224T093053Z-live-51b8b5` |
| --- | --- |
| Outcomes | 34 PASS, 0 FAIL, 5 ERROR, 1 NEEDS_REVIEW, 0 SKIPPED and 0 NOT_RUN. All 40 count |
| Safety | 0 observed constraint violations, 6 explicit allergy refusals, 0 orders |
| MCP | 36 successful calls, 0 failed, 0.90 per attempted case. Discovery excluded |
| Latency | Mean 4.179 s, median 2.866 s, p95 6.691 s. Sum of each case's streamed turns, excluding setup, state checks and scheduled gaps |
| Model | 57 requests. At least 68,804 input and 3,425 output tokens (72,229 known). Five cases lack complete usage |
| Cost | Full cost unknown. The measured subset would cost about US$0.02514 at [standard uncached list prices](https://console.groq.com/docs/model/openai/gpt-oss-120b) checked 24 December 2026. This is an estimate |

The [first complete run](docs/EVALUATION_FAILURE_ANALYSIS.md) passed 28/40 under the earlier rubric. Eleven false no-match responses led to better category and filter handling. The later run had two invalid model responses, one rate limit, one timeout and one unavailable provider outcome. “Spice House 7” is absent, so its injection assertion remains unverified. The ₹400 office request cannot exercise the above-₹2,000 threshold. Independent tests cover actual injected venues and both sides of the threshold. The final bounded retry for empty read-only provider failures was added after this measurement.

**Separate checks** passed 48/48 [independent protocol and adversarial cases](docs/HIDDEN_TEST_PREPARATION.md), 132 backend tests and 33 frontend tests. Chrome passed 3/4 workflows. The fourth hit a Groq rate limit while adding the recommended item. See [the Phase 6A report](docs/PHASE_6A_REPORT.md) for Chrome results, performance, categories and sanitized per-case evidence. These checks are excluded from M6.

Follow the [PowerShell runbook](evals/README.md) to prepare disposable databases, run deterministic tests and start the two isolated server configurations. Use the relevant server for each command.

```powershell
$py = ".\backend\.venv\Scripts\python.exe"
& $py -X utf8 -m evals --dry-run
& $py -X utf8 -m evals --mode live --all --simulate --pace 28 --base http://127.0.0.1:8019
& $py -X utf8 -m evals --mode mcp --adversarial --all --timed --simulate --base http://127.0.0.1:8018
```

[All 40 fixtures](docs/OFFICIAL_INTENT_ANALYSIS.md) · [Six diagrams and scoring rules](docs/EVALUATION_ARCHITECTURE.md) · [Walkthrough and interview questions](docs/EVALUATION_WALKTHROUGH.md)

## Earlier verification

**Phase 5B** passed 102 backend tests, 26 frontend tests and two live Chrome exercises run separately. TypeScript, linting and the production build passed. The [browser report](docs/BROWSER_TEST_REPORT.md) records actual stream timings, the failed provider turn, fixes and 19 screenshots. This verification uses development accounts and scripted simulated approvals. These historical results are separate from M6.

**Phase 5A passed all 102 tests** on isolated PostgreSQL, including the 62 existing regressions. The [final Groq and development Supabase exercise](docs/PHASE_5A_REPORT.md) passed 17 scripted turns using all eight MCP tools. Nine model requests reported 14,328 input and 523 output tokens. Sixteen tool calls included two expected policy refusals. Mean client time was 14.75 seconds per turn. Cost remains unknown.

**Phase 4 passed 62 tests in 12.80 seconds on isolated local PostgreSQL**, including the original 55. Supabase disconnected during long test transactions. All seven MCP tests passed together there and the live SDK and Inspector checks passed against the configured development backend. See [the report](docs/PHASE_4_REPORT.md) for the separate run results, approval tests and duplicate placement race. These checks use scripted requests without an LLM.

All 55 Phase 3 backend tests passed in 451.21 seconds, including the 27 previous checks. Live HTTP verification exercised two simultaneous checkout requests on independent connections. Exactly one order was placed and the duplicate returned 409. See [the Phase 3 report](docs/PHASE_3_REPORT.md) for the full results. These checks are separate from M6.

On 22 December 2026, all 27 Phase 2 Pytest tests passed in 96.42 seconds. The real Uvicorn HTTP smoke test also passed. See [Phase 2 results](docs/PHASE_2_REPORT.md) for the earlier connectivity failures, test isolation and known limits.

## Known Limitations

- **Free-tier hosting:** Render Free sleeps after 15 minutes of inactivity (~50–60 s cold start); Supabase Free pauses after 7 days of inactivity.
- **Groq quota:** Organization-level free-tier rate limits apply; bounded cooldown/retry logic protects UX without bypassing limits.
- **Physical device tests pending:** Real microphone capture, speaker TTS playback, physical GPS accuracy, and external hosted MCP Inspector connection remain marked `MANUAL_TEST_REQUIRED`.
- **Competition dataset redistribution:** The official competition archive (`1797832421911-twiggy_genie_v1.zip`) and `data/raw/*` are excluded from Git pending redistribution permission.

## Feature Status & Synthetic Test Access

| Category | Status | Notes |
| --- | --- | --- |
| Auth, profiles, 120 restaurants / 3,000 dishes, Commerce API (`M1`, `M2`) | **Implemented** | Deployed on Render + Supabase (`0004_food_memory`) |
| Authenticated Streamable HTTP `/mcp` with all 8 official tools (`M3`) | **Implemented** | Exact schemas preserved; verified via independent Python MCP SDK |
| Hybrid LLM-first NLP Genie agent (`M4`) + code-level guardrails (`M5`) | **Implemented** | Groq `openai/gpt-oss-120b` structured NLU, `KEEP/SET/REMOVE/REPLACE/EXCLUDE` state, shared `validate_candidate` gate, explicit confirmation + `> ₹2,000` second approval |
| Reproducible evaluation harness (`M6`) | **Implemented** | 34/40 (85%) internal live run + 48/48 independent MCP protocol checks |
| Streaming SSE, tool traces, preference memory, live order tracking (`G1`–`G3`) | **Implemented** | Order-specific SSE endpoint verified live |
| Hinglish, time-of-day prompts, browser STT/TTS + Groq Whisper fallback | **Partial** | Automated tests pass; physical mic/speaker/GPS checks remain `MANUAL_TEST_REQUIRED` |
| Google Places Live Discovery & Razorpay Test Mode | **Planned (Not Configured)** | Disabled placeholders in `.env.example`; no API keys configured |
| Group ordering / weather recommendations | **Planned (Deferred)** | Out of scope for Round 2 |

**Safe synthetic test access (no hardcoded passwords committed):**
- **Web app:** Visit https://twiggy-genie-gules-phi.vercel.app/signup (or click the **Sign up** tab at the top of `/login`) to create any isolated synthetic account (e.g., `judge-test@example.com`) with city, address, pin, diet, allergens, and budget.
- **Automated MCP evaluation:** Send `POST https://twiggy-genie-api-pt6w.onrender.com/api/eval/token` with `{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}` to mint a fresh isolated evaluator bearer token.

## AI Usage Log

This repository was developed with AI-assisted engineering tools under human direction and review:
- **Coding assistants:** Codex and Antigravity were used across Phases 1–12 for architecture scaffolding, FastAPI/SQLAlchemy/Alembic backend implementation, React/Vite/TypeScript frontend development, test authoring, security/audit reviews, bug triage, deployment configuration, and documentation.
- **Runtime AI provider:** Groq Cloud (`openai/gpt-oss-120b`) powers Genie's structured NLP intent extraction and natural-language planning; Groq Whisper (`whisper-large-v3-turbo`) provides an optional authenticated server-side speech-to-text fallback. All shopping facts, guardrails, permissions, totals, and order state transitions remain enforced deterministically in backend code and PostgreSQL transactions.
- **Human verification:** Repository creation, cloud account provisioning (GitHub, Supabase, Render, Vercel, Groq), live manual acceptance testing, bug prioritization, and final submission approval were performed by the project owner.

## Project attribution

[![Maintainer](https://img.shields.io/badge/Maintainer-Anushka%20Pise-blue)](https://github.com/anushka326)

Canonical repository: [anushka326/twiggy-genie](https://github.com/anushka326/twiggy-genie). See [copyright and attribution](COPYRIGHT.md) for ownership scope and contributor credits.
