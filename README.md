# Twiggy Genie

Order food through an MCP-capable assistant or a web chat. Built for AccioJob India AI Open 2026, Round 2, AI Engineer — Build.

**Phase 3 commerce.** The authenticated API now supports catalogue search, menus, single-restaurant carts, guarded checkout, order history and simulated delivery. No LLM, payment or real dispatch is involved. Remote MCP, Genie and end-to-end agent evaluation are still planned.

Read [the commerce flow diagrams](docs/COMMERCE_FLOW.md), [Phase 3 verification and PowerShell walkthrough](docs/PHASE_3_REPORT.md) and [REST contract](docs/API_CONTRACT.md).

## Run the backend on Windows

Use Python 3.12 and a PostgreSQL database. Run from the repository root. Skip virtual environment creation if it already exists. Keep an existing private `.env`.

```powershell
if (!(Test-Path backend/.venv)) { py -3.12 -m venv backend/.venv }
$py = ".\backend\.venv\Scripts\python.exe"
& $py -m pip install -r backend/requirements.txt
& $py -m pip check
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

Set `DATABASE_URL` and `JWT_SECRET` privately as described in the [Phase 2 report](docs/PHASE_2_REPORT.md). Have the official files in `data/raw/` using the inspection step below. Run these commands once for setup and repeat after new migrations.

```powershell
& $py -m alembic -c backend/alembic.ini upgrade head
& $py -X utf8 scripts/seed_database.py
& $py -m pytest backend/tests -q -ra
& $py -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --no-access-log
```

Open [Swagger UI](http://localhost:8000/docs), [health](http://localhost:8000/health) and [readiness](http://localhost:8000/ready). See the [PowerShell account walkthrough](docs/PHASE_2_REPORT.md) for signup and login. Never expose the database URI or JWT secret to the frontend.

### Upgrading a seeded Phase 2 workspace

Stop the old local server in its own terminal before starting the new one. Keep the existing `.env`. No new dependencies or catalogue import are needed.

```powershell
$py = ".\backend\.venv\Scripts\python.exe"
& $py -m alembic -c backend/alembic.ini upgrade head
& $py -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --no-access-log
```

For a live demonstration in another terminal run `.\backend\.venv\Scripts\python.exe scripts/verify_commerce.py --development`. This creates two evaluator users and two simulated orders in the local server's configured database. Use only a development server. The normal Pytest suite uses temporary PostgreSQL schemas and rollback instead.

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

The proposed React frontend streams chat and displays tool calls and the cart. The Python agent and external assistants both use the official MCP SDK over Streamable HTTP. FastAPI and the MCP adapters call the same commerce services, which enforce ownership and safety in PostgreSQL transactions.

| Location | Purpose |
| --- | --- |
| [Official brief](PROBLEM_STATEMENT.md) and [checklist](REQUIREMENTS_CHECKLIST.md) | Requirements, acceptance tests, points and pending work |
| [Architecture](ARCHITECTURE.md) | System diagram, database design, ETA, simulator, agent and frontend |
| [API contract](docs/API_CONTRACT.md) and [security design](docs/SECURITY_DESIGN.md) | Official interface, proposed schemas, checkout and adversarial tests |
| [Implementation plan](IMPLEMENTATION_PLAN.md) | Phase 2 steps, daily targets through 27 December and evaluation method |
| [Contributor guidance](AGENTS.md) and [environment template](.env.example) | Workflow and future settings. No real credentials |
| `backend/app/` | `api`, `models`, `schemas`, `services`, `guardrails`, `mcp`, `agent` and `core` packages |
| `backend/tests/`, `frontend/`, `evals/` | Backend tests and future web app and end-to-end evaluation harness |
| `scripts/`, `data/raw/`, `docs/` | Inspector, ignored local data and design references |

The backend packages live inside `app` to give them one import root and avoid shadowing the future `mcp` SDK with a top-level package. Use the repository-root commands above.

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

The `/mcp` endpoint is planned for Phase 4. Once implemented, configure MCP Inspector for Streamable HTTP at `$base/mcp`. Supply the Authorization header privately. Discover `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order` and `cancel_order`. Show the preview and wait for yes before using its confirmation ID. Above ₹2,000 ask again. See [proposed input and output types](docs/API_CONTRACT.md).

## Evaluation status

All 55 Phase 3 backend tests passed in 451.21 seconds, including the 27 previous checks. Live HTTP verification exercised two simultaneous checkout requests on independent connections. Exactly one order was placed and the duplicate returned 409. See [the Phase 3 report](docs/PHASE_3_REPORT.md) for the full results. These checks are separate from M6.

On 22 December 2026, all 27 Phase 2 Pytest tests passed in 96.42 seconds. The real Uvicorn HTTP smoke test also passed. See [Phase 2 results](docs/PHASE_2_REPORT.md) for the earlier connectivity failures, test isolation and known limits.

**No end-to-end results yet.** The data inspection is separate from M6. Run at least 25 supplied intents through the implemented agent and MCP server, aiming for all 40. Publish the run command and settings, attempted and successful cases, constraint violations, mean tool calls, latency and cost here after a real run. Include a failure analysis and disclose missing measurements.
