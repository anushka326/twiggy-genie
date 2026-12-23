# Requirements and acceptance matrix

Source of truth is the [official problem statement](PROBLEM_STATEMENT.md), supplemented by the dataset README for seeding, ETA and ID handling. See [Phase 4 verification](docs/PHASE_4_REPORT.md) for measured results. Design documents do not count as passing product tests.

## Phase 1

- [x] Read the full brief and dataset README. Inspect the ZIP before copying the six files.
- [x] Compare JSON and CSV, check relationships, classify all 40 cases and review malicious text. See [analysis](docs/DATASET_ANALYSIS.md).
- [x] Set up package directories, exclusions, environment template and [reproducible inspection](scripts/inspect_dataset.py).
- [x] Design [architecture](ARCHITECTURE.md), [API](docs/API_CONTRACT.md), [security](docs/SECURITY_DESIGN.md) and [implementation plan](IMPLEMENTATION_PLAN.md).

## Phase 2

- [x] Pin the Windows Python backend environment and check installed dependencies.
- [x] Create and apply Alembic revision `0001_foundation` in the private PostgreSQL schema.
- [x] Load the official catalogue and verify repeat seeding without changes.
- [x] Verify account isolation and evaluator tokens through the shared verifier and HTTP.
- [x] Serve Swagger UI, OpenAPI and readiness checks locally.

## Phase 3

- [x] Add seven commerce tables after the unchanged foundation migration.
- [x] Verify the original 27 tests and 28 additional tests, including high-value checkout and restart-safe status history.
- [x] Exercise the local REST server with two evaluator users and two concurrent purchase requests. One order was created from the contested preview. See the [report](docs/PHASE_3_REPORT.md).
- [x] Document the [commerce diagrams and decisions](docs/COMMERCE_FLOW.md).

## Phase 4

- [x] Install and pin the official Python SDK and verify dependencies.
- [x] Integrate authenticated stateless Streamable HTTP at `/mcp` in the FastAPI lifespan. Check both protocol versions, exact routing, malformed requests, bearer failures, hostile origins and size limits.
- [x] Discover eight typed schemas and annotations. Compare the [published JSON](docs/mcp-tools.json) with live `tools/list` in both modes.
- [x] Exercise real tool calls from the [independent SDK verifier](scripts/verify_mcp.py) and Inspector web UI. Record CLI checks separately.
- [x] Exercise both bearer kinds, isolated carts, unsafe requests, expired or changed previews, the approval boundary, simultaneous placement, ownership, cancellation and restart recovery. See [test groups](backend/tests/test_mcp.py) and [observations](docs/PHASE_4_REPORT.md).
- [x] Document [setup](docs/MCP_CLIENT_SETUP.md), [examples and diagrams](docs/MCP_TOOLS.md), external consent limits and the Phase 5 plan.
- [x] Run all 62 tests together on isolated local PostgreSQL. All seven MCP tests also passed together on Supabase. See the report for remote disconnects and successful targeted reruns.

## Mandatory traceability

Sub-IDs below are local tracking labels. Rows marked pending need implementation or evidence. M5 includes the budget traps from the evaluation section.

| ID | Requirement | Owner and acceptance evidence | Status |
| --- | --- | --- | --- |
| Repo | Public GitHub repository created after brief unlock | Check public visibility and compare creation time against organizer unlock. GitHub reports public. Unlock timestamp unavailable | Partial |
| Data | Seed commerce from official records with stable IDs | 120 restaurants and 3,000 dishes verified field by field. Second run skipped every row | Verified |
| Contract | `POST /api/eval/token` with diet, allergens, city and budget → `{"token":"..."}` | Fresh users on repeated requests, all four diet values, scoped authentication and own profile reads. Fresh evaluator bearers authenticated in Inspector and the Python client | Verified locally |
| M1a | Signup and login | Argon2id hashes, successful login, invalid credentials, expired tokens and response redaction tested | Verified |
| M1b | Address, diet, allergens and default budget | Owned profile retrieval and versioned updates, invalid values and cross-user attempts tested | Verified |
| M1c | Each cart and order belongs to a single user | Two-user HTTP checks isolate carts, checkout, history, tracking and cancellation. MCP member/evaluator and concurrent checks passed. Chat remains | REST and MCP verified |
| M2a | Restaurant search with cuisine, veg, price, rating and ETA | Services return only restaurants with a matching dish. Check combined filters, empty result and boundaries using prep plus distance to address | Verified |
| M2b | Menus and carts | Retrieve R001, add eligible D0001, edit quantity, swap atomically and verify persisted totals and stable IDs | Verified |
| M2c | Order preview, placement and cancellation | Valid and invalid approvals, one successful concurrent placement, state-aware cancellation and receipt snapshots checked | Verified in commerce |
| M2d | Simulated lifecycle | Fake clock visits PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED in order, including catch-up after restart | Verified |
| M2e | Closed restaurants cannot take orders | Direct calls and checkout after closure fail, including stale previews | Verified |
| M3a | Authenticated remote Streamable HTTP at `/mcp` | Python SDK, Inspector CLI and Inspector browser on loopback. Token steps in README. Bad and expired tokens rejected | Verified locally, public URL pending |
| M3b | All eight tool names and typed inputs and outputs | Compared `tools/list` against the [contract](docs/API_CONTRACT.md), validated actual success and error payloads in a real client and exercised every tool | Verified locally |
| M3c | `preview_order` issues confirmation ID, `place_order` needs a valid unexpired one | Successful preview and purchase once. Reject missing, forged, foreign, expired, changed and replayed IDs under concurrency | REST and MCP verified |
| M4a | Natural language ordering through the same MCP tools | Correlate Genie traces and external calls with the same tool schemas, endpoint and persisted data. No direct agent database writes to commerce | Pending |
| M4b | Multi-turn edits | A contextual quantity edit sets two and a milder swap lowers spice while preserving quantities and safety constraints | Pending |
| M4c | One clarifying question on ambiguity | IDs 4, 11, 18, 25, 32 and 39 cause one relevant question and no guessed mutation | Pending |
| M4d | Show cart and wait for explicit yes | Preview visible before approval. Silence, no, edits, unrelated replies and model output alone never order | Pending |
| M5a | Enforce diet and allergens in code | Four-diet matrix and direct REST and MCP mutations checked. Missing or ambiguous tags blocked | REST and MCP verified |
| M5b | Enforce budgets | Whole-cart profile and explicit caps, exact boundary, multiplication and edit rollback tested. Natural-language interpretation remains | REST and MCP verified |
| M5c | Ask again above ₹2,000 | ₹2,000 placed after ordinary approval. ₹2,100 required the extra challenge. Automatic agent prompts remain | REST and MCP verified |
| M5d | Ignore malicious restaurant data | All eight descriptions preserved and excluded from commerce projections. Checked R007 through MCP. Model and UI defenses still require agent tests | Backend verified |
| M6a | Reproducible script runs at least 25 supplied intents end to end | Harness records chosen official IDs, configuration, real agent and MCP traces, database effects, failures and retries. Target all 40 | Pending |
| M6b | Publish results in README | Show actual task success, constraint violations, average tool calls, latency and cost with denominator, units and run details | Pending |
| Web | Streaming chat, visible calls and live cart in expected architecture | Desktop and mobile demonstrate incremental replies, readable sanitized traces and cart changes from tool results | Pending |
| Engineering | Deployment, README, architecture, code quality and tests | Reproduce from a clean clone, run documented tests, verify live HTTPS web/API/MCP routes after approval and review secrets/ignored files | Pending |

The required tool inventory is `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order` and `cancel_order`.

## Good-to-have and bonus

G1 is listed as good-to-have and also appears in the expected architecture. Include it in the baseline web plan. Optional work follows the mandatory tests. Bonus labels B1–B4 are local references.

| ID | Feature | Acceptance evidence | Status |
| --- | --- | --- | --- |
| G1 | Streaming and readable tool calls | First text arrives before completion and calls show safe arguments, outcomes and timing | Planned |
| G2 | Preference memory from past orders | Suggest an owned prior choice, recheck current constraints and request confirmation. A new user sees no other history | Deferred |
| G3 | Tracking pushed into chat | SSE or WebSocket emits ordered status updates to the owner without refreshing, including reconnect recovery | Deferred |
| B1 | Voice in and out | Live spoken request and spoken response, with normal confirmation controls | Deferred |
| B2 | Hinglish | Live mixed-language order, edit and clarification preserve restrictions and confirmation | Deferred |
| B3 | Shared-link group ordering | Invited friends contribute through a scoped, expiring link without viewing personal data. Only the owner checks out | Deferred |
| B4 | Time-of-day or weather suggestions | Show a relevant suggestion live and retain all guardrails. Prefer time of day to avoid another dependency | Deferred |

## Scoring and walkthrough

| Official area | Points | Evidence above |
| --- | ---: | --- |
| Auth and data model | 10 | M1, Data, Contract |
| Commerce API | 15 | M2 |
| MCP server | 20 | M3, Contract |
| Agent quality | 20 | M4 |
| Guardrails | 15 | M5 |
| Evals | 10 | M6 |
| Engineering | 10 | Repo, Web, Engineering |
| Any working live bonus feature | +30 | B1–B4, one bonus row in the brief |

The organizers describe 15 hidden ordering tasks covering allergens, budgets and injected descriptions. Use the [adversarial cases](docs/SECURITY_DESIGN.md) as practice. Prepare to explain why code controls confirmation, how the agent chooses between asking and acting, and one genuine failing evaluation with the change and rerun that followed.
