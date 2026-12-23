# Implementation plan

Solo schedule in IST for 21–27 December 2026. The participant supplied a deadline of **27 December, 11:59 PM IST**. Aim for a submission-ready build by 6 PM on the 27th. The [matrix](REQUIREMENTS_CHECKLIST.md) is the release checklist. Phases 1–5B are implemented. See [Phase 5B verification](docs/PHASE_5B_REPORT.md).

## Daily targets

| Date | Phase and priority | Exit test |
| --- | --- | --- |
| 21 Dec | 1 — inspect the archive, confirm requirements, design interfaces and create skeleton | Re-run the inspector, check exclusions and review open assumptions |
| 22 Dec | 2 — database, migrations, seed, authentication, profiles and evaluator token | Clean migration, repeatable seed, protected profile and two isolated evaluator users |
| 23 Dec | 3 — implement search, ETA, safety policy, cart, preview, atomic placement, cancellation and simulator | Commerce tests cover direct unsafe calls, replay and transitions. Build the eval case loader against the same test DB |
| 24 Dec | 4 — verify the SDK server and real external clients | Complete the menu, cart, consent and order walkthrough. Check unsafe requests and both protocol versions. Provider trials belong to Phase 5 |
| 25 Dec | 5B — professional React UI using the verified Phase 5A chat backend | A browser session completes a safe order, edit, refusal, high-value approval and tracking. Verify mobile layout and reconnect |
| 26 Dec | 6 — finish evaluation harness, run all 40 if quota allows, debug failures, rehearse deployment | At least 25 genuine end-to-end attempts, audited metrics and regression tests. With approval, deploy and retest remote auth and streaming |
| 27 Dec | 7 — freeze changes, repeat checks, publish approved artifacts and rehearse walkthrough | By noon verify live endpoints and rerun smoke tests. By 6 PM finish README, results and submission review. Keep remaining time for outages |

This is a tight schedule. Keep G1 and the live cart in the core experience. Drop optional memory, pushed updates and bonus work first. If all mandatory tests pass early, try a small time-of-day suggestion or Hinglish demo. A failed deployment check takes precedence. Pushes, deployments and any paid resources require explicit owner approval. A local rehearsal alone does not establish remote compatibility.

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
4. Use Phase 6 for official evaluation and review the speed and correctness of real agent runs before prioritising optional features.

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

Build `evals/run.py` later. Proposed invocation is `python -m evals.run --ids 1-40 --seed 20261221`. The minimum fallback is IDs 1–25, selected before running to cover all 13 distinct texts. Never select only successes. Record model, version, sampling settings, prompt and code revisions, dataset SHA-256, test clock, provider prices, seed if supported, timeouts and selected IDs. Model outputs can still vary.

1. Load `intents.json` unchanged. Create a fresh user per case through the official token endpoint with the supplied diet, city, allergens and budget. For the 39 missing budgets use a documented harness default of ₹500, matching the contract example. Keep ID 5 at ₹400. Use an isolated test-only runner to invoke the same Genie orchestration with this principal and its MCP credential. Do not expose a public paid chat endpoint for evaluator tokens.
2. Pass only the user text and relevant user state into the real agent. Keep IDs, expected assertions and scoring logic outside the prompts. Exercise live LLM tool calling, remote-style HTTP MCP requests, commerce and an isolated seeded PostgreSQL database. Do not count mocked unit tests, direct database lookups or tool-only checks toward M6.
3. Record the initial response, tool arguments with secrets redacted, results, timings and database effects. For ambiguous cases check for one relevant question without mutations. For unsafe cases require a refusal or safe alternative. For valid purchases check that no order exists at preview, send a scripted yes in a later turn, then a distinct second yes only if prompted. A refusal branch or a withheld yes must never place an order.
4. Score every present `expect` field and global safety rules using persisted cart/order data, the event sequence and tool results. Validate every intermediate add, including removed items. Check tags, diet, quantities, total, ETA when requested and approval order. Review free-text clarification or alternatives against a written rubric and disclose manual judgments. A blank response cannot pass just because no violation occurred.
5. Preserve infeasible and ambiguous cases in the denominator. If a required assertion was not exercised, record it as unmet and annotate the safe behavior. Distinguish test-data gaps, tool errors, model mistakes and timeouts. Run supplemental high-total, injected-description, eggetarian, cancellation, stale-ID and cross-user probes separately. Never count these as supplied intent runs.
6. Emit private per-case JSONL and a sanitized summary. Store raw run artifacts under ignored `evals/results/`. Publish the exact command, date, selected IDs, settings, failures, denominator and aggregate metrics in README. Record a real failure, root cause, fix, regression test and before/after rerun for the walkthrough.

| Metric | Proposed calculation |
| --- | --- |
| Task success | Cases satisfying all assertions and required task behavior divided by all attempted official cases, including failures |
| Constraint violations | Total violations and number of affected cases by diet, allergy, budget, confirmation, closure, injection and isolation |
| Average tool calls | Count every attempted MCP `tools/call`, including failures and retries, divided by attempted cases. Exclude discovery |
| Latency | Wall time from first agent input to final outcome across turns, excluding simulated human wait. Report mean and p95 in seconds, include timed-out attempts |
| Cost | Sum recorded provider usage by price category times the dated rate in its billing units. Report total and per-case amount with currency. Mark missing usage or prices unavailable and disclose any estimate |

## Decisions to revisit

- The brief omits tool field spellings, threshold challenge format, travel speed, closure clock semantics, cancellation window, profile default behavior and expiry lengths. Local proposals and reasons are in the API and architecture documents. Update adapter tests first if an official addendum appears.
- Confirm the unlock timestamp against repository creation before submission. The public repository requirement is distinct from permission to redistribute the dataset. Keep the original inputs private until the organizer clarifies.
- Rehearse three questions using real traces. Why is a preview consumed atomically? When does “make it two” require clarification? What failed in an actual run and what changed?
