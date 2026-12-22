# Phase 2 • PostgreSQL, authentication and catalogue seeding

22 December 2026 · AccioJob India AI Open · AI Engineer, Build

## Delivered

The [official brief](../PROBLEM_STATEMENT.md) fixes the evaluator route, four diet values, fresh account behavior, token shape and future MCP bearer requirement. The organization of the application schema, member routes, TTL, limits and city-only location estimate are engineering decisions. The [API document](API_CONTRACT.md) distinguishes implemented routes from proposals.

| Component | Code | Responsibility |
| --- | --- | --- |
| Application | [Factory](../backend/app/application.py), [entry point](../backend/app/main.py) | FastAPI, CORS, JSON request summaries, request IDs, safe errors, throttling, liveness, readiness and Swagger |
| Configuration | [Settings](../backend/app/core/config.py), [sessions](../backend/app/core/database.py) | Root environment file, Psycopg engine and one SQLAlchemy session per request |
| PostgreSQL | [Models](../backend/app/models/foundation.py), [revision 0001](../backend/migrations/versions/0001_foundation.py) | Users, profiles, restaurants and dishes in the private `twiggy` schema |
| Import | [Seed command](../scripts/seed_database.py) | Validate local v1 inputs, insert missing records and verify stored fields in one transaction |
| Accounts | [Router](../backend/app/api/accounts.py), [types](../backend/app/schemas/accounts.py), [services](../backend/app/services/accounts.py), [JWT](../backend/app/core/security.py) | Signup, login, own profile, isolated evaluator accounts and shared bearer verification |
| Verification | [Tests](../backend/tests/) | Database tests, account API tests, input checks and live HTTP smoke test |

## Setup in Windows PowerShell

Use Python 3.12 from the repository root. The verified environment used 3.12.4. The [requirements lock](../backend/requirements.txt) lists the full resolved set, including Pydantic email validation, Psycopg binaries and the Argon2 backend. No global Python packages are required.

```powershell
if (!(Test-Path backend/.venv)) { py -3.12 -m venv backend/.venv }
$py = ".\backend\.venv\Scripts\python.exe"
& $py -m pip install -r backend/requirements.txt
& $py -m pip check
if (!(Test-Path .env)) { Copy-Item .env.example .env }
git check-ignore .env backend/.venv/pyvenv.cfg
```

This workspace already has a working private configuration. On another machine configure the following in the root `.env`. Keep the actual values out of source control, command history and chat.

| Setting | Role |
| --- | --- |
| `DATABASE_URL` | PostgreSQL connection URI for a database where the migration user may create a schema. The tested connection used Supabase's session pooler. Copy the project connection URI privately and percent-encode reserved password characters. Use `postgresql://` or `postgresql+psycopg://` |
| `JWT_SECRET` | Private high-entropy signing key. Use at least 32 random bytes and retain the same value across restarts. The settings reader enforces a minimum of 32 characters |
| `JWT_ALGORITHM` | Explicitly restricted to HS256. JWT headers cannot select a different algorithm |
| `ACCESS_TOKEN_TTL_MINUTES` | Positive lifetime up to 1,440 minutes. Default 30. The existing `ACCESS_TOKEN_EXPIRE_MINUTES` spelling is also accepted |
| `JWT_ISSUER`, `JWT_API_AUDIENCE`, `JWT_MCP_AUDIENCE` | Issuer and distinct intended recipients. The template defaults work locally |
| `APP_ENV` | `development` or `dev` locally, `test` or `production` for the other modes |
| `ALLOWED_WEB_ORIGIN` | Comma-separated explicit browser origins. Default `http://localhost:5173` |
| `TEST_DATABASE_URL` | Optional separate PostgreSQL test database in development. Required when testing from production mode. Never point this to production |

To generate a signing key for a **newly copied template only**, this command fills a blank line and refuses to replace an existing key. It prints no secret.

```powershell
& $py -c "from pathlib import Path; import secrets; p=Path('.env'); s=p.read_text(encoding='utf-8-sig'); assert s.splitlines().count('JWT_SECRET=')==1; p.write_text(s.replace('JWT_SECRET=\n','JWT_SECRET='+secrets.token_urlsafe(48)+'\n'),encoding='utf-8')"
```

Use the [Supabase connection guide](https://supabase.com/docs/guides/database/connecting-to-postgres) when selecting the URI. The engine requires encrypted remote connections and supports stricter certificate verification through the DSN. It disables [Psycopg automatic prepared statements](https://www.psycopg.org/psycopg3/docs/advanced/prepare.html) for pooler compatibility. Keep the application schema out of public database APIs. Restrict the runtime database role separately before deployment.

### Migrate and seed from local files

Run the following commands on the developer machine. For a fresh clone obtain the [organizer archive](https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797832421911-twiggy_genie_v1.zip) and run `python -X utf8 scripts/inspect_dataset.py --extract` once. Leave the ZIP and raw records ignored. Nothing needs to be uploaded to GitHub to populate the hosted database.

```powershell
& $py -X utf8 scripts/inspect_dataset.py
& $py -m alembic -c backend/alembic.ini upgrade head
& $py -m alembic -c backend/alembic.ini current
& $py -X utf8 scripts/seed_database.py
& $py -X utf8 scripts/seed_database.py
```

Alembic creates the schema, version metadata and four tables. The migration is forward-only to prevent accidental data deletion. Use reviewed follow-up revisions for changes. The application never runs `create_all` on startup.

The importer compares raw files against the pinned ZIP if present, validates required fields, checks CSV parity and complete ID sequences, then verifies exactly 25 dishes per restaurant. It compares every existing record before inserting missing records. Conflicts abort the transaction and must be investigated. No updates or deletions are permitted. A preflight failure before records can be counted reports an unknown invalid count. A failed transaction returns a nonzero exit status.

### Observed Supabase results

The development connection reached PostgreSQL 17.12 through the session pooler. The `twiggy` schema was absent before the migration.

| Run | Table | Inserted | Updated | Skipped | Invalid | Verified total |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| First | restaurants | 120 | 0 | 0 | 0 | 120 |
| First | dishes | 3,000 | 0 | 0 | 0 | 3,000 |
| Repeat | restaurants | 0 | 0 | 120 | 0 | 120 |
| Repeat | dishes | 0 | 0 | 3,000 | 0 | 3,000 |

The verified row comparison preserves duplicate names, distinct IDs, all 430 zero-spice entries and eight untrusted descriptions. The `scheduled_at` helper handles overnight display hours, with an exclusive closing time. The catalogue's `is_open` remains authoritative. Profile budgets and dish prices use integer INR. Coordinates and ratings use fixed-precision database numbers.

## Start and verify

```powershell
& $py -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --no-access-log
```

Visit [Swagger UI](http://localhost:8000/docs). `GET /health` tests process liveness. `GET /ready` checks table access and the presence of restaurant and dish rows. The seed command performs the full catalogue comparison. Stop the server with Ctrl+C.

### Walkthrough in a second PowerShell window

These examples create real member and evaluator rows in the configured development database. For a rollback-only demonstration use the automated smoke test below instead. Use a unique demo email for each signup. Responses containing bearer tokens stay in variables. Do not share their contents.

```powershell
$base = 'http://localhost:8000'
Invoke-RestMethod "$base/health"
Invoke-RestMethod "$base/ready"
$email = "demo-$([guid]::NewGuid().ToString('N'))@example.org"
$credential = Get-Credential -UserName $email -Message 'Choose a unique demo password of at least eight characters'
$login = @{email=$email; password=$credential.GetNetworkCredential().Password}
$profile = @{
    address='Demo delivery point'; city='Bengaluru'; lat=12.97; lng=77.59
    diet='veg'; allergens=@('peanut'); budget=500
}
$body = @{email=$email; password=$login.password; profile=$profile} | ConvertTo-Json -Depth 4
$signup = Invoke-RestMethod "$base/api/auth/signup" -Method Post -ContentType 'application/json' -Body $body
$member = Invoke-RestMethod "$base/api/auth/login" -Method Post -ContentType 'application/json' -Body ($login | ConvertTo-Json)
$headers = @{Authorization="Bearer $($member.access_token)"}
Invoke-RestMethod "$base/api/auth/me" -Headers $headers
Invoke-RestMethod "$base/api/profile" -Headers $headers
$profile.budget = 600
Invoke-RestMethod "$base/api/profile" -Method Put -Headers $headers -ContentType 'application/json' -Body ($profile | ConvertTo-Json)

$testProfile = @{diet='veg'; allergens=@('peanut'); city='Bengaluru'; budget=500}
$eval = Invoke-RestMethod "$base/api/eval/token" -Method Post -ContentType 'application/json' -Body ($testProfile | ConvertTo-Json)
$evalHeaders = @{Authorization="Bearer $($eval.token)"}
Invoke-RestMethod "$base/api/auth/me" -Headers $evalHeaders
Invoke-RestMethod "$base/api/profile" -Headers $evalHeaders
Remove-Variable credential,login,body,signup,member,headers,eval,evalHeaders
```

The member should have a ₹600 budget after the update. The evaluator should have its own ₹500 budget, a different subject, a null address and `approximate_location=true`. `GET /api/me` and partial `PATCH /api/me` retain the Phase 1 profile route. Supply address, city, latitude and longitude together for location changes.

## Explain the security flow

1. Email validation and case normalization happen before persistence. The database uniqueness constraint resolves racing signups. Argon2id hashes passwords with library-managed salts, following [OWASP password storage guidance](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html). Responses use explicit public models. Unknown users and incorrect passwords share an error.
2. The server signs a JWT with the user UUID in `sub`, purpose, issuer, audience, issue time and expiry. The [PyJWT verifier](https://pyjwt.readthedocs.io/en/stable/api.html) uses the configured algorithm, validates claims and checks the account. Database queries take ownership from that subject. An arbitrary supplied user ID cannot select someone else's profile.
3. `POST /api/eval/token` requires only the four official fields. It uses the mean latitude and longitude of all restaurants in that city because the official request omits coordinates. Each request creates an independent expiring user without a password. The MCP audience works with the shared verifier and the two read-only account views. Member-only profile writes reject it.
4. Rate limits are per client address, path and process over a 60-second window. The limits are 20 signups, 30 logins and 120 evaluator requests. Structured request summaries omit bodies, authorization headers and query strings. Do not enable SQL parameter logging.

## Tests and remaining work

```powershell
& $py -m pytest backend/tests -q -ra
& $py -m pytest backend/tests -q -m "not postgres"
& $py backend/tests/smoke_http.py
```

Stop any existing server on port 8000 before the smoke test. Tests use a random application schema inside an uncommitted PostgreSQL transaction. The migration receives the temporary schema explicitly and ORM queries translate the schema name. Individual writes join savepoints. The outer transaction is rolled back at the end. The separate HTTP verification starts a real Uvicorn listener on loopback and stops it in a finally block.

**Measured Pytest results on 22 December 2026.** The final `python -m pytest backend/tests -q -ra` run passed all 27 tests in 96.42 seconds, with zero failures, errors or skips. Fourteen database-independent checks also passed in a separate run. Tests cover clean migrations, foreign keys, repeat import, rollback after interruption, official IDs, overnight schedules, zero spice, malicious descriptions, Argon2id, duplicate signup, login failures, JWT signature, expiry, issuer and audience, profile ownership, all four evaluator diets, identical requests yielding separate users, CORS and rate limiting.

An earlier full run encountered Supabase connection timeouts. After a longer connection timeout, another run passed 19 tests before a second database connection failed and the first connection closed. The final suite reuses a single connection for both temporary schemas, groups eight invalid profile inputs under a single signup and disables the optional Pytest cache that encountered a Windows permission warning. All eight validation assertions remain. No database test was skipped. `pip check` found no broken requirements.

**Measured HTTP results.** Swagger HTML and OpenAPI returned 200. Readiness returned 200. Signup returned 201. Login, profile GET and PUT, the evaluator POST and both authenticated evaluator reads returned 200. The smoke test rolled back its temporary data.

**Current limits.** Database connectivity depends on the network and pooler. City coordinates are approximate for evaluators. A single-process limiter is suitable for this development phase. Distributed rate limits, expired evaluator cleanup, separate runtime privileges and operational monitoring remain future work. MCP Inspector, order guardrails, the web agent and M6 have not run. No production service was deployed.

**Next phase.** Follow the [commerce plan](../IMPLEMENTATION_PLAN.md) for cart and order migrations, search, ETA, policy validation, confirmation, cancellation and simulated tracking. The [checklist](../REQUIREMENTS_CHECKLIST.md) tracks evidence separately from design.
