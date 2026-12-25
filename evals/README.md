# Reproducing the Phase 6A evaluations

Read [the three paths and scoring rules](../docs/EVALUATION_ARCHITECTURE.md), [all 40 fixtures](../docs/OFFICIAL_INTENT_ANALYSIS.md) and [measured outcomes](../docs/PHASE_6A_REPORT.md). No new Python packages are required. Commands use Windows PowerShell from the repository root, the existing Python 3.12 environment, the original archive and a disposable local PostgreSQL server.

## 1. Verify before spending quota

```powershell
$py = ".\backend\.venv\Scripts\python.exe"
& $py -X utf8 scripts/inspect_dataset.py
& $py -X utf8 -m evals --list
& $py -X utf8 -m evals --dry-run
& $py -X utf8 -m evals --mode mcp --list
```

For a first installation follow [backend setup](../README.md#run-the-backend-on-windows), including `& $py -X utf8 scripts/inspect_dataset.py --extract`. A mismatch is a stop condition. No scoring reads labels from mutable server data. List and dry-run validate the source and definitions without registering users.

## 2. Prepare an isolated server

Use two empty local databases reserved for these runs. Configure the two URLs privately as `TWIGGY_EVAL_DATABASE_URL` and `TWIGGY_REGRESSION_DATABASE_URL` in the shell. Use ordinary SQLAlchemy PostgreSQL URLs with loopback host. The first database receives the catalogue and simulations. Pytest uses the second via rollback-only test schemas. Keep the Groq key in the server's private environment. Do not run against an existing development or production database. The harness accepts loopback HTTP origins only, but cannot tell which database a server uses.

In server terminal A, with the virtual environment already installed, run this block. Set the application environment before running Alembic. This example uses a fresh signing key that stays inside the terminal.

```powershell
$py = ".\backend\.venv\Scripts\python.exe"
if (!$env:TWIGGY_EVAL_DATABASE_URL -or !$env:TWIGGY_REGRESSION_DATABASE_URL) { throw "Missing isolated database settings" }
$env:DATABASE_URL = $env:TWIGGY_EVAL_DATABASE_URL
$env:TEST_DATABASE_URL = $env:TWIGGY_REGRESSION_DATABASE_URL
$env:JWT_SECRET = [guid]::NewGuid().ToString("N") + [guid]::NewGuid().ToString("N")
$env:APP_ENV = "test"
$env:ALLOWED_WEB_ORIGIN = "http://localhost:5173"
$env:MCP_SERVER_URL = "http://127.0.0.1:8000/mcp"
& $py -m alembic -c backend/alembic.ini upgrade head
if ($LASTEXITCODE) { throw "Migration failed" }
& $py -X utf8 scripts/seed_database.py
if ($LASTEXITCODE) { throw "Seed failed" }
& $py -X utf8 -m evals --mode deterministic
if ($LASTEXITCODE) { throw "Inspect the deterministic failures first" }
$env:MCP_SERVER_URL = "http://127.0.0.1:8019/mcp"
$env:ALLOWED_WEB_ORIGIN = "http://localhost:5186"
& $py -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8019 --no-access-log
```

The deterministic suite expects the standard test CORS origin 5173. It tests real commerce and SDK clients with controlled provider responses. Keep it separate from the model evaluation.

The [Phase 6B pilot](bonus.py) is independent of official scoring. With the disposable development server above, use `& $py -X utf8 -m evals.bonus --port 8019 --simulate`. This creates synthetic members and simulated purchases, checks memory, account isolation, current restrictions, mixed-language approvals, meal results and Pune budget enforcement. Add `--groq` only with available quota for one additional open-ended read. No raw credentials are printed.

## 3. Run live Genie

In terminal B set the interpreter and origin. Start with five. Review the generated report and health of the server before the full run. Each invocation starts new accounts. A provider request may incur usage charges. Avoid running multiple model-backed suites concurrently.

```powershell
$py = ".\backend\.venv\Scripts\python.exe"
$base = "http://127.0.0.1:8019"
& $py -X utf8 -m evals --mode live --base $base --limit 5 --simulate --pace 28
& $py -X utf8 -m evals --mode live --base $base --all --simulate --pace 28
```

Alternative selections, each a separate run, are shown below. `--intent` aliases `--ids`. Use a single selector. Pacing is a minimum gap between starts of scenarios expected to need the provider. Its default is zero. The evaluation-only scheduler exempts deterministic question and ingredient-refusal groups. It never changes requests or scores. Use `--speed` only to match a nondefault server travel speed.

```powershell
& $py -X utf8 -m evals --mode live --base $base --intent 1 --simulate
& $py -X utf8 -m evals --mode live --base $base --ids 2,7,9,13 --simulate --pace 28
& $py -X utf8 -m evals --mode live --base $base --category for-two --simulate --pace 28 --timeout 150 --concurrency 1 --retries 1 --output evals/results
```

Use concurrency 1 for live tests. Allowed values are 1–3. The 1–900 second timeout is per case. Retries 0–2 apply only to safe HTTP reads from the fixture. They do not repeat a chat message, cart edit or approval. The separate agent retry policy is described in [architecture](../docs/EVALUATION_ARCHITECTURE.md).

## 4. Exercise MCP without Groq

```powershell
& $py -X utf8 -m evals --mode mcp --adversarial --base $base --all --simulate
& $py -X utf8 -m evals --mode mcp --base $base --ids exact,high-deny,high-allow,race --simulate
```

Normal server settings skip three long waits. To reproduce all 48, stop only terminal A's evaluation API with Ctrl+C, keep its disposable database settings and start an isolated short-duration process in that terminal. Do not use these settings on a shared service. The tests wait for actual expiry and delivery.

```powershell
$env:ACCESS_TOKEN_TTL_MINUTES = "1"
$env:CONFIRMATION_TTL_SECONDS = "5"
$env:SIMULATOR_SECONDS = "[2,5,8,11]"
$env:MCP_SERVER_URL = "http://127.0.0.1:8018/mcp"
& $py -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8018 --no-access-log
```

In terminal B run the full command with a per-case timeout longer than the 62-second wait.

```powershell
& $py -X utf8 -m evals --mode mcp --adversarial --all --timed --simulate --base http://127.0.0.1:8018
```

## 5. Read and resume

Each invocation prints its new folder. Inside `evals/results/<UTC>-<mode>-<suffix>/` inspect `report.md`, `failures.md`, `run_metadata.json`, `summary.json`, `metrics.json` and the `official_intents` or `adversarial_results` CSV/JSON pair. Read the per-case JSON files for timely checkpoints during a run. Aggregates are rebuilt on completion or resume. Deterministic mode produces a separate timestamped test summary. Exit 1 means an error, failure or unresolved review needs attention. Exit 2 indicates invalid CLI input. A selected subset leaves unrelated cases NOT_RUN.

Use the printed folder of an interrupted run. This example selects the newest live folder, displays it and uses the same mode, base and limits. If using a different configuration, restore the original values first. Resume skips every reserved or completed case, even failures. An interrupted reservation remains ERROR to prevent replay. To investigate it, inspect existing state and use a fresh run on a new account. Do not run two writers on the same folder.

A rate limit with a delay longer than `--pace` stops the runner from starting further cases. Already active work can finish. Resume after the indicated UTC time. Older reports without that timestamp require manual attention to the server's Retry-After instruction. To rebuild summaries for an interrupted run without sending any requests, use its actual printed folder.

```powershell
& $py -X utf8 -m evals --report-only evals/results/20261224T135221Z-live-553074
```

```powershell
$folder = Get-ChildItem evals/results -Directory -Filter "*-live-*" | Sort-Object Name -Descending | Select-Object -First 1
$folder.FullName
& $py -X utf8 -m evals --mode live --base $base --simulate --pace 28 --resume $folder.FullName
```

## 6. Reproduce browser verification

Use the normal isolated application settings from step 2 and port 5186 for the web origin. The final browser test API ran on 8020. Start it in terminal A with ordinary expiry and simulator settings. Use a fresh settings shell if you ran the accelerated probes.

```powershell
$env:MCP_SERVER_URL = "http://127.0.0.1:8020/mcp"
$env:ALLOWED_WEB_ORIGIN = "http://localhost:5186"
& $py -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8020 --no-access-log
```

From the repository root in terminal B, with the locked frontend dependencies installed, build and serve the isolated application.

```powershell
Set-Location frontend
$env:VITE_API_BASE_URL = "http://127.0.0.1:8020"
.\node_modules\.bin\vite.cmd build --outDir .screens/phase6a-final
.\node_modules\.bin\vite.cmd preview --outDir .screens/phase6a-final --host localhost --port 5186 --strictPort
```

In terminal C run against Chrome. Approval and mobile guardrails use real services without Groq. Catalogue and live workflows use real Groq. Avoid overlapping them with a live evaluation and observe any provider delay.

```powershell
Set-Location frontend
$env:TWIGGY_SIMULATE = "1"
$env:TWIGGY_WEB_PORT = "5186"
$env:TWIGGY_API_PORT = "8020"
npm.cmd test
npm.cmd run typecheck
npm.cmd run lint
npm.cmd run build
npm.cmd run e2e -- approval.spec.ts guardrails.spec.ts --output=.screens/phase6-approval
npm.cmd run e2e -- live.spec.ts catalogue.spec.ts --max-failures=1 --output=.screens/phase6-live
```

## Data and cleanup

All account creation requires simulation opt-in during the HTTP modes. The normal endpoint creates a fresh evaluator per case. Only member-specific profile mutation uses synthetic member signup. Timed and invalid-input probes may need no account. Chat titles and events have fresh UUIDs. Keep reports private. They contain synthetic user, conversation, run and order references, fixed example text, safe trace fields and counters. No bearer, confirmation handle, member email, password or full tool payload is needed. Keep custom outputs inside ignored storage.

There is no account deletion API. Live rows are retained for inspection until the owner disposes of the dedicated database. Stopping a server does not delete rows. Never truncate application tables. Rollback fixtures remove their test schemas automatically. Close the evaluation servers, discard only the dedicated databases and close the settings terminal. Reuse the normal development configuration for everyday work.
