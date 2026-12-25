# Implementation plan

Solo schedule in IST for 21–27 December 2026. The participant supplied a deadline of **27 December, 11:59 PM IST**. Aim for a submission-ready build by 6 PM on the 27th. The [matrix](REQUIREMENTS_CHECKLIST.md) is the release checklist. Phases 1–6A are implemented. [Phase 5C verification](docs/PHASE_5C_REPORT.md) covers images, location, nearest-first ranking and the testing handoff. [Phase 6A](docs/PHASE_6A_REPORT.md) measures the live agent and published MCP contract.

## Daily targets

| Date | Phase and priority | Exit test |
| --- | --- | --- |
| 21 Dec | 1 — inspect the archive, confirm requirements, design interfaces and create skeleton | Re-run the inspector, check exclusions and review open assumptions |
| 22 Dec | 2 — database, migrations, seed, authentication, profiles and evaluator token | Clean migration, repeatable seed, protected profile and two isolated evaluator users |
| 23 Dec | 3 — implement search, ETA, safety policy, cart, preview, atomic placement, cancellation and simulator | Commerce tests cover direct unsafe calls, replay and transitions. Build the eval case loader against the same test DB |
| 24 Dec | 4 — verify the SDK server and real external clients | Complete the menu, cart, consent and order walkthrough. Check unsafe requests and both protocol versions. Provider trials belong to Phase 5 |
| 25 Dec | 5B — professional React UI using the verified Phase 5A chat backend | A browser session completes a safe order, edit, refusal, high-value approval and tracking. Verify mobile layout and reconnect |
| 26 Dec | 6B — review measured failures, rehearse the walkthrough and deployment checks | Preserve [M6 evidence](docs/PHASE_6A_REPORT.md). Verify remote auth and streaming only after deployment approval |
| 27 Dec | 7 — freeze changes, repeat checks, publish approved artifacts and rehearse walkthrough | By noon verify live endpoints and rerun smoke tests. By 6 PM finish README, results and submission review. Keep remaining time for outages |

Protect the verified checkout, live cart, memory, streaming and tracking paths during release preparation. Rehearse Hinglish, voice and the time suggestion on the target device. Leave shared ordering and weather for a later review. Pushes, deployments and any paid resources require explicit owner approval. A local rehearsal alone does not establish remote compatibility.

## Phase 2 implementation record

1. Verified the archive on Python 3.12.4 and installed pinned [backend dependencies](backend/requirements.txt) under `backend/.venv`. No MCP, LLM or frontend packages were installed.
2. Used private server settings and Supabase PostgreSQL. Tests create a random schema in a rollback-only transaction. A distinct test URL is supported and required for production mode.
3. Created the FastAPI app factory, settings, request-scoped sessions and Alembic revision `0001_foundation` for the four foundation tables. Applied the migration to a fresh application schema and separate temporary schemas.
4. Seeded the original 120 restaurants and 3,000 dishes transactionally, verified all fields and reran with zero inserts or updates.
5. Implemented signup, login, bearer verification, profile reads and updates, and `POST /api/eval/token`.
6. Added Pytest coverage and a live Uvicorn HTTP smoke test. See the [report](docs/PHASE_2_REPORT.md) for results and commands.

## Phase 3 implementation record

1. Applied revision `0002_commerce` for carts, items, edit retry IDs, confirmations, orders, receipt lines and status events. Conversation tables stay in Phase 5.
2. Implemented combined restaurant and dish filters, per-dish ETA, deterministic ranking and bounded results.
3. Implemented shared eligibility checks, atomic cart changes and structured policy errors.
4. Implemented expiring previews, separate high-value approval, transactional placement, cancellation and clock-driven order history. See the [HTTP and test evidence](docs/PHASE_3_REPORT.md).

## Phase 4 implementation record

1. Pinned official SDK 2.4.0 alongside the existing FastAPI stack. The same process serves REST and stateless Streamable HTTP at exactly `/mcp`.
2. Bound every transport request to its verified member or evaluator principal. Shared service sessions run on worker threads.
3. Published [eight typed tools](docs/MCP_TOOLS.md). Added a real [SDK client](backend/app/mcp/client.py), [loopback tests](backend/tests/test_mcp.py) and an [independent verification script](scripts/verify_mcp.py).
4. Exercised all tools with the SDK and Inspector. See [results](docs/PHASE_4_REPORT.md) and [reproduction steps](docs/MCP_CLIENT_SETUP.md).

## Phase 5A implementation record

The [Genie walkthrough](docs/AGENT_ARCHITECTURE.md) explains the four completed steps below. The [pilot](docs/PHASE_5A_REPORT.md) records failures and changes. The official evaluation remains separate.

1. Integrated Groq and live schema discovery. The provider key stays on the server. Each proposed action and its arguments pass independent checks.
2. Applied `0003_chat`. Linked conversation state and redacted traces to the authenticated owner and kept approval proofs outside model context.
3. Bound each approval to a distinct authenticated turn. Added deadlines, replay protection, single-use checkout and uncertain mutation handling.
4. Streamed verified text, tool progress and cart or receipt updates. Tested hostile catalogue data and refusals.

## Phase 5B implementation record

1. Added a React and TypeScript SPA with responsive discovery, preference management, conversations, shared cart, order history and MCP developer hub.
2. Integrated authenticated streaming, structured cards, readable tool activity, separate prompt-bound decisions and server status updates.
3. Added deterministic tests and an opt-in Playwright development exercise. See [browser evidence](docs/BROWSER_TEST_REPORT.md) for screens, measurements, failed attempts and coverage limits.
4. Keep live, direct MCP, deterministic and browser results separate. Use the [failure log](docs/EVALUATION_FAILURE_ANALYSIS.md) to prioritize remaining work.

### Accounts and settings

| When | Prepare | Purpose |
| --- | --- | --- |
| Phase 2 | Local PostgreSQL or an authorized Supabase project, separate test DB, private signing secret | `DATABASE_URL`, `TEST_DATABASE_URL` and `JWT_SECRET`. Set issuer, API and MCP audiences and expiry |
| Phase 4 | Existing credentials and local Inspector | No LLM account required. See [Windows commands](docs/MCP_CLIENT_SETUP.md) |
| Phase 5A | Private Groq API key | Configurable native tool calling verified. Usage recorded. Cost remains unknown |
| Phase 5B | Stable Node.js LTS with compatible React, Vite, TypeScript and Tailwind versions | Lock frontend dependencies after a clean build. Only the public backend URL belongs in the browser |
| Phase 6 | Existing GitHub account, Vercel, Railway **or** Render, Supabase if hosted | Confirm source visibility, HTTPS URLs, allowed origin, database connection, secret storage and streaming behavior after approval |

Keep the tested dependency set pinned. Run `pip check`, SDK and Inspector interoperability checks when upgrading. Keep tokens out of walkthroughs, issue reports, public configuration and screenshots.

## Reproducible evaluation design

[The CLI](evals/README.md) now runs three independent modes. [Phase 6A](docs/PHASE_6A_REPORT.md) records the actual pilot, first full run, changes, rerun and independent protocol checks. Keep failures in the primary attempted denominator. Never combine controlled provider results, SDK tests or Chrome checks with live task success.

1. Verify the archive and create one fresh evaluator per original profile. Use ₹1,500 when no budget is supplied to avoid an artificial restriction on two servings. This supersedes the early ₹500 assumption. Keep the official ₹400 and every lower user cap.
2. Send original text to authenticated chat and validate SSE, structured tool activity and owner-scoped state. Keep expected outcomes outside the application. For a feasible confirmation example, select a verified item and stop at the saved question. The official examples contain no affirmative follow-up.
3. Verify actual approvals, races, expiry, time zones, injection, lifecycle and account separation in separate SDK and deterministic tests. Store timestamped, redacted evidence locally. Publish only the metrics and sanitized analysis.
4. Phase 6B kept the official profiles and missing venue unchanged. Separate synthetic checks exercise the ₹400 ceiling and ₹2,100 approvals.

## Phase 6B implementation record

1. Bounded provider recovery, structured failure categories and cooldown passed deterministic checks. A live retry recovered one search. Direct filtered MCP recovered another.
2. Applied `0004_food_memory` after an isolated rollback rehearsal and target check. Verified ranking, cancellation, owner isolation, reset and repeat checkout across logins.
3. Added mixed-language ordering, a meal suggestion, microphone drafts and optional speech playback. [Results](docs/PHASE_6B_REPORT.md) separate live, simulated and unverified device evidence.
4. Shared ordering, weather and alternative providers remain deferred. Phase 7A should rehearse a private hosted environment with HTTPS, secrets, unbuffered streaming, the public MCP path and rollback checks. Obtain approval before publishing. [Readiness](docs/DEPLOYMENT_READINESS.md) lists the gates.

## Pre-deployment location and payment review

Completed local browser, commerce and MCP checks on synthetic Pune pins. Kept location review explicit and used a local catalogue hint. No banking service or third-party address lookup was added. Next validate [device access and checkout](docs/LIVE_LOCATION_AND_PAYMENT_TESTING.md) on the approved HTTPS origin.

## Decisions to revisit

- The brief omits tool field spellings, threshold challenge format, travel speed, closure clock semantics, cancellation window, profile default behavior and expiry lengths. Local proposals and reasons are in the API and architecture documents. Update adapter tests first if an official addendum appears.
- Confirm the unlock timestamp against repository creation before submission. The public repository requirement is distinct from permission to redistribute the dataset. Keep the original inputs private until the organizer clarifies.
- Rehearse three questions using real traces. Why is a preview consumed atomically? When does “make it two” require clarification? What failed in an actual run and what changed?
