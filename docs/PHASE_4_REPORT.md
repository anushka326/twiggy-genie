# Phase 4 verification and walkthrough

**23 December 2026 · Windows · local integration.** Twiggy serves eight authenticated tools on `http://localhost:8000/mcp` in the same FastAPI process as the existing Commerce API. The independent Python client and the official Inspector browser interface each completed a simulated order, tracking and cancellation. No model, payment provider, production deployment or official agent evaluation was involved.

## What to explain in the walkthrough

| Time | Demonstration |
| --- | --- |
| 0–3 min | Show the [architecture](../ARCHITECTURE.md) and [five diagrams](MCP_TOOLS.md). A client learns operations from the server, then calls them over HTTP. REST and MCP share one set of Commerce rules |
| 3–6 min | Obtain one fresh evaluator through the official endpoint. Connect Inspector privately. Show the protocol version and eight names. Compare the input fields for search and placement |
| 6–10 min | Find D0001, show its ₹343 price and 37-minute estimate for this profile. Try a peanut conflict and a quantity above the budget. Show the unchanged cart |
| 10–14 min | Add one unit, preview, pause for approval, place the simulation, track and cancel before the 60-second preparation boundary. Hide IDs and credentials |
| 14–17 min | Explain the ₹2,000 boundary, second challenge, stale snapshot checks and why racing duplicate calls cannot create a second order |
| 17–20 min | Show real tests, the redacted verification summary and unresolved human consent issue. Explain the future Genie coordinator and the separate M6 evaluation |

**MCP in plain language.** A client can ask for the list of tools and the JSON each expects. That is discovery, `tools/list`. Calling one of those tools with arguments is invocation, `tools/call`. Streamable HTTP is the transport that carries those messages to one URL. This server chooses a JSON response for completed requests. The bearer tells the backend which user owns the request. The SDK handles protocol details. Commerce calculates eligibility, totals and state transitions in code. For example, an assistant can ask to buy a dish, but the database price and the authenticated profile decide whether it can enter the cart.

## Implementation and compatibility

- The [official Python SDK](https://github.com/modelcontextprotocol/python-sdk) and `mcp-types` are pinned to **2.4.0**. Python 3.12.4, FastAPI 0.168.4, Starlette 1.11.2, Pydantic 2.14.4 and SQLAlchemy 2.1.10 remained in the existing virtual environment. `pip check` reported no broken requirements. Python compilation and Node syntax checks passed.
- FastAPI passes the original path to an ASGI endpoint which delegates to the SDK's `Server.streamable_http_app`. The parent lifespan runs the SDK session manager and shuts it down before engine disposal. This follows the [SDK ASGI lifecycle](https://py.sdk.modelcontextprotocol.io/run/asgi/) while using an exact route to avoid a prefix or slash redirect. Stateless operation requires no server session affinity. The database persists the actual cart, confirmations, receipts and timeline.
- SDK legacy mode exercised **2025-11-25** initialization and initialized notification. Auto mode exercised **2026-07-28** discovery. Both discovered all eight tools. The complete [schema snapshot](mcp-tools.json) matched live discovery in both modes. No compatibility claim is made for other protocol versions, hosted services or commercial assistants.
- One bearer per request is verified by the existing signature, issuer, audience, purpose, subject, account and expiry checks. The evaluator route returns only `{"token":"..."}`. Members supply their login access token. Neither tool arguments nor a session ID identify the owner. No additional OAuth login was introduced. See [security boundaries](SECURITY_DESIGN.md).
- A short-lived authentication session returns the verified principal. The SDK receives the request-local identity without its Authorization header. Each tool runs shared synchronous services in an AnyIO worker with its own closing SQLAlchemy session. No REST loopback requests, duplicate pricing policy, new tables or migrations were added.

## Tool surface

The [contract](API_CONTRACT.md) distinguishes requirements and engineering choices. The [reference](MCP_TOOLS.md) includes complete examples, schema links, annotations and a confirmation sequence.

| Exact name | Minimum input | Successful output |
| --- | --- | --- |
| `search_restaurants` | `{}` | Bounded matching restaurants and qualifying example dishes |
| `get_menu` | `restaurant_id` | Restaurant, eligible dishes and per-dish estimates |
| `add_to_cart` | `dish_id` for default add, or `action:"clear"` alone | Revalidated cart. Also supports set, remove and replace |
| `view_cart` | `{}` | Owned cart, quantity, totals, ETA and effective limits |
| `preview_order` | `{}` | Quote, safe destination summary, private ID, expiry and approval requirement |
| `place_order` | `confirmation_id` and `approval:"yes"`, plus challenge ID on step two | Placed receipt or additional confirmation challenge |
| `track_order` | `order_id` | Status, timeline, ETA and cancellation eligibility |
| `cancel_order` | `order_id` | Owned cancelled receipt when eligible |

Tool success and failure both include JSON in `structuredContent` and matching text in `content[0].text`. The SDK sets `isError:true` for tool failures. For example, attempting three D0001 units with an ₹800 budget yields this business payload.

```json
{"ok":false,"error":{"code":"BUDGET_EXCEEDED","message":"Reduce the quantity or choose a lower-priced dish.","retryable":false,"details":{"total":1029,"budget":800,"difference":229}}}
```

A protected transport request with an invalid token returns HTTP 401. Unknown tools produce JSON-RPC −32602. Unknown methods produce −32601. A known tool with missing approval returns `INVALID_INPUT`. Missing or expired ownership proof can never place an order. A valid high-value challenge is a successful intermediate result.

## Observed verification

### Independent real Python client

[The reusable script](../scripts/verify_mcp.py) passed twice against the live local server with the development database. Each run created two fresh Bengaluru vegetarian evaluators with a peanut exclusion and an ₹800 budget. A and B below are report labels for one run. Verification uses scripted affirmative decisions.

| Check | Measured result |
| --- | --- |
| Fresh bearers and discovery | Both protocols connected. Eight names and 16 input/output schemas checked |
| Search and menu | R001, D0001 Mysore Masala Dosa, ₹343, estimated 37 min |
| Guardrails | D0010 returned `ALLERGEN_CONFLICT`. Three D0001 units returned `BUDGET_EXCEEDED` |
| Cart and preview | One item for A at ₹343. Concurrent view for B was empty. Preview matched A's cart |
| Placement failures | ID without approval returned `INVALID_INPUT`. B's attempt with A's ID returned `INVALID_CONFIRMATION` |
| Simultaneous placement | Two live SDK clients for A submitted the same test approval. One placed the order and one returned `INVALID_CONFIRMATION` |
| Tracking and cancellation | A's simulated order was trackable and cancelled. B's tracking and cancellation both returned `NOT_FOUND`. A's replay failed |
| Exit | All client contexts closed. The verifier returned exit code 0 without printing bearer, approval or order IDs |

A separate cross-interface probe found identical menu and cart responses. A REST addition appeared in MCP. An MCP clear invalidated a REST preview, the stale placement failed and the evaluator's REST order history remained empty.

### Official MCP Inspector

The [official Inspector](https://github.com/modelcontextprotocol/inspector) 2.20.0 CLI discovered all eight names and invoked `search_restaurants`. Its browser interface was also exercised in a temporary headless Chrome profile with the local Inspector backend and a fresh ₹500 evaluator. The Protocol view showed 2025-11-25, initialized notification and list. The Tools view showed eight names. Search, menu, add, view and preview returned D0001 or the expected ₹343 total. A scripted explicit test assertion produced `placed`, tracking returned `PLACED` and cancellation returned `CANCELLED`. The Inspector and temporary browser were closed.

Installed Node 26.2.0 was below the version required on its release line. npm 11.13.0 initially failed during a Node preinstall download. Using the pinned Windows x64 binary in the npm cache provided Node 26.12.1 without a global upgrade. A separate check verified the [launcher](../scripts/inspect_mcp.mjs) starts the UI and requests its own evaluator. The editable Inspector catalog persisted a dummy custom header in a disposable exercise. The launcher uses an in-memory header and read-only configuration. Keep all Inspector output private.

**Development side effects.** The two script runs created four evaluator accounts and two subsequently cancelled orders. The Inspector browser walkthrough created a third cancelled simulation. Protocol, CLI, schema, cross-interface and setup probes also created fresh short-lived evaluator accounts. These live checks used the configured development database. Expiration blocks access. Automatic deletion of expired rows has not been implemented. The automated suite uses separate rollback-only schemas.

### Pytest and data integrity

**Complete run · 62 passed in 12.80 seconds, zero failures, errors or skips.** All 55 prior tests and seven MCP tests ran together against an isolated local PostgreSQL 16.2 instance. Its random port was bound to 127.0.0.1 with password authentication. Only the test process received a temporary `TEST_DATABASE_URL` and signing key. No private environment file changed. Each temporary schema was rolled back and the server was stopped. The temporary [pgserver distribution](https://pypi.org/project/pgserver/0.1.4/) supplied test binaries only. The application continues to use Supabase.

- The existing 55 tests cover accounts, evaluator contracts, seed fidelity, database invariants, cart and checkout policy, simulated events and REST behavior. Seven new tests use actual HTTP on ephemeral loopback ports. They run a real Uvicorn lifespan and the official SDK. The tests serialize access to a single isolated SQLAlchemy Connection while the live race uses separate pooled transactions.
- The new groups cover both protocol versions and schemas, HTTP authentication and negotiation, malicious origins and oversized requests, combined filters, vegetarian and Jain conflicts, peanut, budget, closure, omitted R007 description, duplicate names, invalid edits, idempotency, mixed restaurants, preview invalidation, simultaneous identities, owner-only actions and replay.
- Tests also rejected expired, forged, foreign and changed approvals, repriced a dish and detected closure after preview. D1354 at ₹100 × 20 placed after one approval. At × 21 the first approval returned a challenge without another order. Retrying the first proof or using a fake challenge failed. A second explicit assertion with both IDs worked. A restarted application reconstructed the five forward states from persisted times and refused late cancellation.
- The read-only dataset check confirmed six byte-identical files with matching CSV/JSON order and values for 120 restaurants and 3,000 dishes. The eight untrusted descriptions remain in the original dataset and are omitted from tool projections.
- A separate local limiter probe received 401 for 240 missing bearers and 429 with a 60-second Retry-After on request 241. Health remained available. A separate client check rejected non-loopback HTTP, credential-bearing URLs, paths, queries and fragments.
- A remote PostgreSQL disconnect interrupted an early regression run after 45 passes. A subsequent full run passed 60 tests including all 55 regressions, then lost its shared test transaction. The two affected tests passed together on a fresh connection in 109.24 seconds. The test fixture now scopes the seeded rollback transaction per module to limit the impact and lifetime of a dropped connection.
- After this change the full Supabase attempt passed all seven MCP tests. A different disconnect during the existing Commerce restart test left the following cancellation test without a transaction. The run finished with 60 passes, one failure and one setup error in 685.52 seconds. Separate transactions contained the outage to one module. The local PostgreSQL run above removes the remote network dependency and gives the complete single-run result. The exact cause of the remote connection losses is unknown.
- Both affected Commerce tests passed on a fresh Supabase connection in 82.91 seconds. Every test passed on Supabase across runs. The uninterrupted 62-test result was measured on local PostgreSQL. Final checks returned `ok` from `/health` and `ready` from `/ready`. The temporary database binaries and Inspector browser profiles were removed.

## Reproduce on Windows

From the repository root with the Phase 3 environment and existing dataset, stop an older server if necessary. The first terminal runs tests followed by the API. `TEST_DATABASE_URL` can point to a distinct local PostgreSQL database with schema creation permission. When omitted in development, the fixture uses temporary schemas in the configured database. The final local verification used `-q -ra --tb=short` instead of verbose progress.

```powershell
$py = ".\backend\.venv\Scripts\python.exe"
& $py -m pip install -r backend/requirements.txt
& $py -m pip check
& $py -m pytest backend/tests -vv --tb=short -ra
& $py -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --no-access-log
```

In a second terminal run

```powershell
.\backend\.venv\Scripts\python.exe -X utf8 scripts/verify_mcp.py --simulate
npx.cmd --prefer-offline --yes --package=node-win-x64@26.12.1 --package=@modelcontextprotocol/inspector@2.20.0 -- node scripts/inspect_mcp.mjs
```

Follow [the 14 Inspector steps](MCP_CLIENT_SETUP.md#walkthrough-in-inspector-2200). Switch the configured server on, open Tools, select **Edit as JSON** and execute one step at a time. Use Ctrl+C to stop a process in its own terminal.

## Changed files

| Purpose | Paths |
| --- | --- |
| New MCP endpoint, models, adapters and reusable client | `backend/app/mcp/server.py`, `schemas.py`, `tools.py` and `client.py` |
| Backend integration and configuration | `backend/app/application.py`, `backend/app/core/config.py`, `backend/app/core/security.py` (documentation only), `backend/requirements.txt`, `.env.example` |
| Verification | New `backend/tests/test_mcp.py`, `scripts/verify_mcp.py` and `scripts/inspect_mcp.mjs`. Updated `backend/tests/conftest.py` |
| Guides and schema export | New `docs/MCP_TOOLS.md`, `docs/MCP_CLIENT_SETUP.md`, `docs/mcp-tools.json` and this report |
| Updated project guidance | `README.md`, `ARCHITECTURE.md`, `IMPLEMENTATION_PLAN.md`, `REQUIREMENTS_CHECKLIST.md`, `docs/API_CONTRACT.md` and `docs/SECURITY_DESIGN.md` |

## Requirement status and next work

| Requirement | Status |
| --- | --- |
| M1 | Authentication, profiles and ownership verified locally across REST and MCP |
| M2 | Commerce, deterministic eligibility and persisted simulated lifecycle verified |
| M3 | Local endpoint, typed tools, authentication, expiration, Python client and Inspector verified. Public deployment remains separate |
| M4 | Natural-language Genie, multi-turn interpretation, clarification and user-turn approval pending |
| M5 | Backend restrictions, extra confirmation and description omission verified. Model behavior and UI handling await Genie |
| M6 | Pending. No sample-intent success rate or cost has been inferred from tool tests |

No additional organizer schemas or client examples were available. The adapter's input choices remain proposals. No public URL, production proxy settings, commercial assistant, payment, frontend or provider has been tested. Remote database latency can affect the demonstration. Local success does not guarantee production connectivity.

For Phase 5, pass a trusted origin and the authenticated user's credential to `connect`. Discover the tools live. Translate validated schemas to the selected provider's format and retain server-side control of mutations. Resolve ambiguous selections before editing. Keep conversation, pending approval, event replay protection and sanitized traces scoped to the user. Never expose either approval ID, bearer or raw tool text to the model. Render untrusted strings safely. Bind each approval to a fresh authenticated turn tied to its displayed prompt. Stream safe replies and cart updates. Bound tool rounds and timeouts. Retry safe reads with limits and reconcile uncertain writes before continuing. Only then measure the full agent path against the official intents.
