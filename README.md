# Twiggy Genie

Order food through an MCP-capable assistant or a web chat. Built for AccioJob India AI Open 2026, Round 2, AI Engineer — Build.

**Phase 5B** adds the React web app to Genie, Commerce and authenticated [MCP](http://localhost:8000/mcp). Discover dishes, edit one shared cart, inspect real tool calls and approve simulated orders. No real payments or deliveries. See [the user guide](docs/USER_GUIDE.md), [Phase 5B report](docs/PHASE_5B_REPORT.md) and [browser evidence](docs/BROWSER_TEST_REPORT.md).

![Twiggy Genie workspace](docs/screenshots/phase-5b/06-recommendation.png)

Start with the [client and Inspector walkthrough](docs/MCP_CLIENT_SETUP.md), [eight tools and diagrams](docs/MCP_TOOLS.md), [contract](docs/API_CONTRACT.md) and [Phase 4 report](docs/PHASE_4_REPORT.md). For Genie see the [walkthrough and seven diagrams](docs/AGENT_ARCHITECTURE.md), [chat API](docs/CHAT_API.md), [frontend guide](docs/FRONTEND_INTEGRATION.md) and [measured results](docs/PHASE_5A_REPORT.md).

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

### Upgrading a seeded Phase 2, 3 or 4 workspace

Stop the old local server first. Preserve the private `.env`. Upgrade to `0003_chat` for two new tables. No reseed is required.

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
| `backend/tests/`, `frontend/`, `evals/` | Backend tests, React SPA and its tests, future official evaluation harness |
| `scripts/`, `data/raw/`, `docs/` | Inspector, ignored local data and design references |

The backend packages live inside `app` to give them one import root and avoid shadowing the `mcp` SDK with a top-level package. Use the repository-root commands above.

## How to obtain a test token

Run this in another PowerShell session with the server running. Each request creates a fresh user. The example keeps the token in memory.

```powershell
$base = 'http://127.0.0.1:8000'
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

Choose **Streamable HTTP**, URL `http://localhost:8000/mcp` and set `Authorization` privately to `Bearer <token>` using the returned value. The server also accepts a member's `access_token`. Use `tools/list` to discover `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order` and `cancel_order`. Invoke them with `tools/call`. Show the preview and wait for explicit approval. Above ₹2,000 show the total again and obtain a separate second approval. The [setup guide](docs/MCP_CLIENT_SETUP.md) covers Inspector and the [tool reference](docs/MCP_TOOLS.md) gives examples and schemas.

## Evaluation status

**Phase 5B** passed 102 backend tests, 26 frontend tests and two live Chrome exercises run separately. TypeScript, linting and the production build passed. The [browser report](docs/BROWSER_TEST_REPORT.md) records actual stream timings, the failed provider turn, fixes and 19 screenshots. This verification uses development accounts and scripted simulated approvals. Official M6 scoring remains pending.

**Phase 5A passed all 102 tests** on isolated PostgreSQL, including the 62 existing regressions. The [final Groq and development Supabase exercise](docs/PHASE_5A_REPORT.md) passed 17 scripted turns using all eight MCP tools. Nine model requests reported 14,328 input and 523 output tokens. Sixteen tool calls included two expected policy refusals. Mean client time was 14.75 seconds per turn. Cost remains unknown.

**Phase 4 passed 62 tests in 12.80 seconds on isolated local PostgreSQL**, including the original 55. Supabase disconnected during long test transactions. All seven MCP tests passed together there and the live SDK and Inspector checks passed against the configured development backend. See [the report](docs/PHASE_4_REPORT.md) for the separate run results, approval tests and duplicate placement race. These checks use scripted requests without an LLM.

All 55 Phase 3 backend tests passed in 451.21 seconds, including the 27 previous checks. Live HTTP verification exercised two simultaneous checkout requests on independent connections. Exactly one order was placed and the duplicate returned 409. See [the Phase 3 report](docs/PHASE_3_REPORT.md) for the full results. These checks are separate from M6.

On 22 December 2026, all 27 Phase 2 Pytest tests passed in 96.42 seconds. The real Uvicorn HTTP smoke test also passed. See [Phase 2 results](docs/PHASE_2_REPORT.md) for the earlier connectivity failures, test isolation and known limits.

**M6 is pending.** The [Phase 5A live exercise](docs/PHASE_5A_REPORT.md) uses genuine Groq requests and simulated consent. It covers selected scenarios separately from official scoring. The data inspection is separate from M6. Run at least 25 supplied intents through the implemented agent and MCP server, aiming for all 40. Publish the run command and settings, attempted and successful cases, constraint violations, mean tool calls, latency and cost here after a real run. Include a failure analysis and disclose missing measurements.
