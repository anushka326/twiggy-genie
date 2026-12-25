# Requirements and acceptance matrix

Source of truth is the [official problem statement](PROBLEM_STATEMENT.md), supplemented by the dataset README for seeding, ETA and ID handling. See [Phase 5B verification](docs/PHASE_5B_REPORT.md) for measured results. Design documents do not count as passing product tests.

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

## Phase 5A

- [x] Apply `0003_chat` after commerce. Test owned history, restart, duplicate events and simultaneous replies.
- [x] Select a live Groq model, discover tools over HTTP, translate permitted definitions, validate both directions and avoid direct shopping service access.
- [x] Verify live recommendation, menu, contextual quantity change, one-question clarification, allergy and budget refusals, injection defense, both confirmation paths, tracking and cancellation. [Exercise](scripts/verify_agent.py) and [measurements](docs/PHASE_5A_REPORT.md).
- [x] Run all 62 existing and 40 agent tests together on isolated PostgreSQL. Check development Supabase separately.
- [x] Document [the agent](docs/AGENT_ARCHITECTURE.md), [prompt design](docs/AGENT_PROMPTS.md), [events](docs/CHAT_API.md) and [frontend handoff](docs/FRONTEND_INTEGRATION.md).
## Phase 5B

- [x] Build the member SPA, public landing page and MCP hub, profile onboarding, discovery, menus, chat, shared cart, review, tracking and history. See [the guide](docs/USER_GUIDE.md).
- [x] Check authenticated POST SSE, display real recommendations and traces, handle duplicate clicks and attach only the current public prompt ID.
- [x] Pass 26 frontend tests, type checking, linting, production build and all 102 backend regressions.
- [x] Verify normal and high-value checkout, denials, cancellation, reload, protected login redirects and stale or expired client controls in Chrome. Review [browser evidence](docs/BROWSER_TEST_REPORT.md) at four widths.
- [ ] Public deployment, physical-device and external production checks remain.

## Phase 5C

- [x] Audit every catalogue name and diet, verify local assets and review representative photos. See [inventory](docs/DISH_IMAGE_INVENTORY.md).
- [x] Show city, address availability, straight-line distance and server ETA. Rank by distance before paging. Test pin changes and all six screen widths.
- [x] Verify Pune discovery, the R077 menu, cart and live recommendation. See [browser evidence](docs/PHASE_5C_REPORT.md#browser-evidence).
- [ ] Developer performs [personal checks](docs/MANUAL_TESTING_GUIDE.md) and records outcomes in the [tracker](docs/MANUAL_TEST_RESULTS.csv).

## Phase 6A

- [x] Verify all 40 fixtures and run a five-case pilot, complete baseline and separate post-change pass. Retain provider errors and unresolved expectations. See [measured outcomes](docs/PHASE_6A_REPORT.md).
- [x] Compare SSE evidence to owner state and immutable catalogue data. Report calls, latency, cost coverage and violations in [README](README.md#evaluation-results).
- [x] Verify all eight tools over the real SDK, including expiry, race, profile changes, all seven allergens and suspicious descriptions. See [48 probes](docs/HIDDEN_TEST_PREPARATION.md).
- [x] Exercise the original backend and frontend regression suites and verify UTC serialization with a non-UTC database session.
- [ ] Resolve ambiguous official premises if organizers issue an addendum. Organizer scores and public HTTPS validation are unavailable.

## Phase 6B

- [x] Verify a bounded retry and cooldown, separate provider errors from invalid arguments and recheck five cases in [targeted results](docs/PROVIDER_RELIABILITY.md).
- [x] Verify migration round trip, account memory, history cutoffs, same-account login, cross-user isolation and separate approvals.
- [x] Run language, clock, browser speech mock, cart and checkout regressions. Preserve eight published schemas and repeat the independent MCP suite.
- [x] Publish [verification evidence](docs/PHASE_6B_REPORT.md), personal checks, [bonus limits](docs/BONUS_FEATURES_REPORT.md) and Phase 7A readiness.
- [ ] Verify microphone capture, voice quality, deployed HTTPS and hosted SSE on target devices after deployment approval.

## Location and checkout audit

- [x] Audit application and database paths for payment services. Keep simulation notices, the existing eight tools and approval gates.
- [x] Verify permission denial, one-shot review, manual correction, location changes, authenticated recommendations and stale preview rejection.
- [x] Compare [six synthetic Pune pins](docs/PUNE_LOCATION_RESULTS.md) and one out-of-area example. Record [browser and API evidence](docs/LIVE_LOCATION_AND_PAYMENT_TESTING.md).
- [ ] Personal checks L01–L31 and HTTPS on actual hardware remain with the owner.

## Mandatory traceability

Sub-IDs below are local tracking labels. Rows marked pending need implementation or evidence. M5 includes the budget traps from the evaluation section.

| ID | Requirement | Owner and acceptance evidence | Status |
| --- | --- | --- | --- |
| Repo | Public GitHub repository created after brief unlock | Check public visibility and compare creation time against organizer unlock. GitHub reports public. Unlock timestamp unavailable | Partial |
| Data | Seed commerce from official records with stable IDs | 120 restaurants and 3,000 dishes verified field by field. Second run skipped every row | Verified |
| Contract | `POST /api/eval/token` with diet, allergens, city and budget → `{"token":"..."}` | Fresh users on repeated requests, all four diet values, scoped authentication and own profile reads. Fresh evaluator bearers authenticated in Inspector and the Python client | Verified locally |
| M1a | Signup and login | Argon2id hashes, successful login, invalid credentials, expired tokens and response redaction tested | Verified |
| M1b | Address, diet, allergens and default budget | Owned profile retrieval and versioned updates, invalid values and cross-user attempts tested | Verified |
| M1c | Each cart and order belongs to a single user | Two-user HTTP checks isolate carts, checkout, history, tracking and cancellation. MCP member/evaluator and concurrent checks passed. Chat ownership tested | Verified locally |
| M2a | Restaurant search with cuisine, veg, price, rating and ETA | Services return only restaurants with a matching dish. Check combined filters, empty result and boundaries using prep plus distance to address | Verified |
| M2b | Menus and carts | Retrieve R001, add eligible D0001, edit quantity, swap atomically and verify persisted totals and stable IDs | Verified |
| M2c | Order preview, placement and cancellation | Valid and invalid approvals, one successful concurrent placement, state-aware cancellation and receipt snapshots checked | Verified in commerce |
| M2d | Simulated lifecycle | Fake clock visits PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED in order, including catch-up after restart | Verified |
| M2e | Closed restaurants cannot take orders | Direct calls and checkout after closure fail, including stale previews | Verified |
| M3a | Authenticated remote Streamable HTTP at `/mcp` | Python SDK, Inspector CLI and Inspector browser on loopback. Token steps in README. Bad and expired tokens rejected | Verified locally, public URL pending |
| M3b | All eight tool names and typed inputs and outputs | Compared `tools/list` against the [contract](docs/API_CONTRACT.md), validated actual success and error payloads in a real client and exercised every tool | Verified locally |
| M3c | `preview_order` issues confirmation ID, `place_order` needs a valid unexpired one | Successful preview and purchase once. Reject missing, forged, foreign, expired, changed and replayed IDs under concurrency | REST and MCP verified |
| M4a | Natural language through authenticated MCP | Real Groq and SDK loopback requests against development Commerce. All eight names exercised | Verified locally including M6 |
| M4b | Multi-turn edits | Live quantity change plus deterministic second option, removal, cheaper or milder swap logic and stale-reference checks | Implemented, broader phrasing pending |
| M4c | One relevant clarification | Live vague request and automated empty-cart edit or missing option. One vague and five context-free edits checked in M6 | Verified on examples |
| M4d | Show preview and wait | Only a distinct prompt-bound authenticated turn can authorize placement. Negative, ambiguous, forged, expired and duplicate attempts tested | Verified locally |
| M5a | Enforce diet and allergens in code | Four-diet matrix and direct REST and MCP mutations checked. Missing or ambiguous tags blocked | REST, MCP and Genie tested |
| M5b | Enforce budgets | Whole-cart profile and explicit caps, exact boundary, multiplication and edit rollback tested. Explicit chat cap retained across turns | Verified on examples |
| M5c | Ask again above ₹2,000 | ₹2,000 placed after ordinary approval. ₹2,100 required the extra challenge. Distinct Genie prompt and second turn verified | Verified locally |
| M5d | Ignore malicious restaurant data | All eight descriptions preserved and excluded from commerce projections. Checked all eight through MCP and four synthetic descriptions through chat. Injected name and model action refusals tested. React escaped-text test passed | Locally verified |
| M6a | Reproducible script runs at least 25 supplied intents end to end | [Runbook](evals/README.md), 40/40 through authentic chat with separate model and MCP evidence, owner state checks and preserved first attempts | Verified locally |
| M6b | Publish results in README | [Measured results](README.md#evaluation-results) and [failure analysis](docs/EVALUATION_FAILURE_ANALYSIS.md) include errors and review cases | Documented |
| Web | Streaming chat, visible calls and live cart | Real browser SSE, expanded trace, recommendation and cart edit. Desktop and responsive workspace checked | Verified locally |
| Engineering | Deployment, README, architecture, code quality and tests | Reproduce from a clean clone, run documented tests, verify live HTTPS web/API/MCP routes after approval and review secrets/ignored files | Pending |

The required tool inventory is `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order` and `cancel_order`.

## Good-to-have and bonus

G1 is listed as good-to-have and also appears in the expected architecture. Include it in the baseline web plan. Optional work follows the mandatory tests. Bonus labels B1–B4 are local references.

| ID | Feature | Acceptance evidence | Status |
| --- | --- | --- | --- |
| G1 | Streaming and readable tool calls | First text arrives before completion and calls show safe arguments, outcomes and timing | Backend and Chrome verified |
| G2 | Preference memory | [Saved tastes and ranking](docs/PREFERENCE_MEMORY.md) across chats and logins, cancellation, reset, current MCP validation and preview | Verified locally |
| G3 | Tracking in chat | Bounded status subscription and shared tracking card. Server-driven PLACED to ACCEPTED and cancellation observed. Forced stream-reconnect testing remains | Implemented locally |
| B1 | Voice in and out | Editable drafts and opt-in response playback, browser API mocks and mobile UI | Implemented, hardware check pending |
| B2 | Hinglish | Authenticated search, cart, memory and approval turns, mixed-language Groq pilot | Verified on supported examples |
| B3 | Shared-link group ordering | Invited friends contribute through a scoped, expiring link without viewing personal data. Only the owner checks out | Deferred |
| B4 | Time of day or weather | Four India-time windows with current MCP results. Weather deferred | Time path verified locally |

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
