# Phase 7A deployment readiness

**Local implementation verified, hosting untested.** This is a proposed release plan. No public deployment, DNS change or hosting purchase has been made.

## Topology

- Use a static HTTPS host with project root `frontend`, output `dist` and client-side route fallback. [vercel.json](../frontend/vercel.json) already rewrites browser routes to `/index.html`. The UI’s `/mcp` page is a guide.
- Use an always-on Python ASGI service for FastAPI, Streamable HTTP MCP and authenticated chat and order SSE. Give it its own HTTPS origin with no path prefix. Preserve the Host header, Authorization, Accept, Content-Type, MCP protocol and session headers and streaming responses. Never route API requests through the frontend HTML rewrite.
- First deploy a single worker with concurrent requests enabled. The agent opens a real HTTP connection back to the same server. It needs a reachable listener during an active chat. Long-lived requests and nested MCP calls need connection headroom. A per-process cooldown is insufficient across multiple replicas.
- Keep PostgreSQL in a nearby region. Use a private Supabase PostgreSQL direct or session pooler URI compatible with Psycopg, an explicitly selected database and TLS. Percent-encode the password. Check IPv4 or IPv6 reachability, pool capacity and certificate settings. Use a migration role for DDL and limit runtime access to the application schema and required objects. Keep raw catalogue files off the static host.
- The simulator calculates state transitions on access using saved placement times. It can catch up on the next read. A sleeping instance still interrupts live tracking and MCP sessions. No assumption about a serverless request lifetime or free plan is made.

## Configuration

Use the server host’s secret manager. Angle-bracket entries are placeholders. Keep `TEST_DATABASE_URL` absent from production. Review [settings](../backend/app/core/config.py) and [defaults](../.env.example) before release.

```dotenv
APP_ENV=production
DATABASE_URL=<private PostgreSQL TLS connection URI>
JWT_SECRET=<at least 32 random bytes encoded as text>
JWT_ALGORITHM=HS256
JWT_ISSUER=twiggy-genie
JWT_API_AUDIENCE=twiggy-api
JWT_MCP_AUDIENCE=twiggy-mcp
ACCESS_TOKEN_TTL_MINUTES=30
ALLOWED_WEB_ORIGIN=https://web.example.org
MCP_ALLOWED_HOSTS=["api.example.org","127.0.0.1:*","localhost:*"]
MCP_SERVER_URL=http://127.0.0.1:8000/mcp
LLM_PROVIDER=groq
GROQ_MODEL=openai/gpt-oss-120b
GROQ_API_KEY=<private verified Groq key>
TRAVEL_SPEED_KMH=20
SIMULATOR_SECONDS=[30,60,120,180]
CONFIRMATION_TTL_SECONDS=300
AGENT_MAX_ITERATIONS=6
AGENT_MAX_TOOL_CALLS=10
AGENT_REQUEST_TIMEOUT=90
AGENT_TOOL_TIMEOUT=35
AGENT_MAX_CONTEXT_MESSAGES=12
AGENT_TRACKING_SECONDS=200
```

The internal URL above assumes port 8000 in the same service. Set the actual port when the host injects PORT. An HTTPS internal origin must also have a matching trusted Host. Use the exact public URL `https://api.example.org/mcp` for external clients. Never accept arbitrary hosts. Set the exact HTTPS frontend origin, including a non-default port if applicable. The server also accepts a comma-separated list of explicit origins. Test preflight for Authorization and JSON. The single public frontend variable is `VITE_API_BASE_URL=https://api.example.org` at build time. Rebuild for each environment.

## Build and release rehearsal

From the repository root, use Python 3.12+ and the pinned [requirements](../backend/requirements.txt) including FastAPI, Uvicorn, MCP SDK, SQLAlchemy, Alembic, Psycopg, HTTP clients, JWT and password hashing. No new dependency for speech or memory. In a private CI job or approved host with the correct secrets, run the following shell commands. Supply PORT or use the 8000 default.

```sh
python -m pip install -r backend/requirements.txt
python -m pip check
python -m alembic -c backend/alembic.ini current
python -m alembic -c backend/alembic.ini upgrade head
python -m alembic -c backend/alembic.ini current
python -m uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port "${PORT:-8000}" --workers 1 --no-access-log
```

Review the actual target and take a restorable backup before the upgrade. Run migrations once per release. Expect `0004_food_memory`. For an empty approved database, **before startup** run `python -X utf8 scripts/inspect_dataset.py --extract` from a private workspace containing the organizer ZIP, then `python -X utf8 scripts/seed_database.py`. Stop on any mismatch. Existing verified databases need only a forward upgrade. Do not upload the archive or raw records to a public build context.

```sh
cd frontend
npm ci
npm run typecheck
npm run lint
npm run build
```

## Hosted smoke tests and rollback

- [ ] Use `GET /health` for process liveness (ok) and `GET /ready` for database connectivity, schema presence and nonempty restaurant and dish tables (ready). An unseeded DB must fail readiness. Neither endpoint measures Groq quota.
- [ ] Open a deep link after refresh. Verify CORS, member login and account isolation. Production chat requires a member. Keep `POST /api/eval/token` and its single-token response available for independent MCP testing. Test all four diets.
- [ ] Connect an independent client to the exact HTTPS endpoint. Check eight tools, bearer rejection, a valid menu and a simulated preview. Confirm rejection of missing, reused, stale and cross-user approvals and observe the second challenge above ₹2,000.
- [ ] Disable proxy buffering and caching for SSE. Allow at least the configured 200-second tracking stream plus margin, check time to first event, disconnects and history recovery. Exercise a live PLACED to ACCEPTED transition, restart and confirm simulator catch-up.
- [ ] On actual HTTPS origins, verify `window.isSecureContext`, microphone permission, input cancellation, user-controlled Send, playback and text fallback. Avoid an iframe or restrictive microphone permissions policy. Test real devices before claiming support.
- [ ] Verify one-shot geolocation under HTTPS with `Permissions-Policy: geolocation=(self)`. Confirm denial, manual entry, accuracy and explicit save on representative devices. Keep coordinates out of URLs, analytics and body logs. Recheck the [Pune and checkout guide](LIVE_LOCATION_AND_PAYMENT_TESTING.md). No payment keys are required.
- [ ] Check cold starts, concurrent self-calls, DB limits, timeout configuration and provider cooldown. Add edge request limits for public token issuance without changing the evaluator contract. Redact headers, query strings, payloads, email, tokens and traces in logs. Confirm the static bundle contains no backend secrets.
- [ ] Keep the prior application artifacts and frontend build. On failure drain traffic, preserve order and confirmation state, revert both artifacts and repeat readiness and checkout checks. The additive memory table can remain. A downgrade to `0003_chat` destroys preferences and cutoff history. Use only an approved, backed-up maintenance window if database rollback is truly required. Reconcile in-flight orders first. Rotate leaked credentials and invalidate affected sessions.

Next obtain hosting approval, test a private staging deployment, resolve streaming or TLS issues, capture redacted evidence, then request separate approval before any public release.
