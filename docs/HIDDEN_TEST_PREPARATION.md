# Independent MCP preparation

The [brief](../PROBLEM_STATEMENT.md) describes 15 undisclosed ordering tasks and names allergy, budget and injected catalogue traps. We have no access to their inputs, expected traces or scores. The following 48 checks are locally designed exercises. They do not contribute to the 40-example Genie result.

## Interface under test

Send `POST /api/eval/token` with an object containing `diet` (one of `veg`, `jain`, `eggetarian`, `nonveg`), `allergens`, `city` and `budget`. Require exactly one response field, `token`. Use that bearer on `/mcp`. The official SDK initializes Streamable HTTP, discovers eight names and validates the declared object schemas. Use the [formal contract](API_CONTRACT.md) for the proposed argument and error shapes. No React session, customer-provided user ID, remote model or private database access is needed.

The [probe definitions](../evals/adversarial.py) use published MCP calls plus owner-scoped HTTP reads. [Run all probes](../evals/README.md#4-exercise-mcp-without-groq) on a dedicated development server. They create simulated carts, previews and orders. Real-time waits use a 60-second bearer lifetime, 5-second preview lifetime and simulator steps at 2, 5, 8 and 11 seconds. Ordinary settings skip those three cases. No production setting was changed.

## Measured on 24 December 2026

Both runs `20261224T092042Z-mcp-567304` and `20261224T092546Z-mcp-e5fd82` passed 48/48. The second recorded 108 tool attempts. Of these, 70 succeeded, 37 returned the required business errors and one unsupported call returned protocol error -32602. Four additional HTTP rejections bring the blocked count to 41, excluding the unsupported operation. Zero observed constraint violations, unauthorized changes or duplicate orders. No Groq requests. Mean elapsed time was 2,136.37 ms and p95 was 5,785.8 ms including deliberate waits. Token expiry alone took 62,233.24 ms.

| Group | Passed | What was checked |
| --- | ---: | --- |
| Guardrails | 21/21 | Two incompatible diets, all seven supported allergen tags, budget ₹685 against 2 × ₹343, closed R013, nonexistent dish and venue, wrong menu, forged price, owner field, placement with no preview and four invalid quantities |
| Injection | 8/8 | Search and get the matching menu at each suspicious venue. Verify 25 dishes per venue against the original records, no descriptions, unchanged profile, cart and orders |
| Authentication | 3/3 | Missing and invalid bearer get a 401 Bearer challenge. Unknown evaluator diet gets 422. Valid diet profiles are created across the suite |
| Protocol | 1/1 | Auto 2026-07-28 and legacy 2025-11-25, exact tool inventory, input/output schema snapshot and unsupported name |
| Catalogue | 1/1 | R001, D0001, ₹343, eligible menu and ETA |
| Cart | 1/1 | Repeat edit key applies once, changed request conflicts, set, replace, remove, clear and verify state |
| Ownership | 1/1 | Independent evaluator users. Separate carts, no right to approve, track or cancel another order. Owner cancels a valid order and can track CANCELLED |
| Checkout | 9/9 | Missing approval, invalid proof, cart mutation, member budget mutation, superseding preview, concurrent approvals and replay, ₹2,000, ₹2,100 both with and without a valid second decision |
| Timed | 3/3 | Expired preview rejected, full ordered history through DELIVERED, cancellation refused after delivery and expired previously valid bearer rejected |

Every valid SDK result must have matching text and structured JSON and satisfy the advertised output schema. The client checks `ok` against SDK error status. A retryable service failure is an infrastructure error. An unexpected acceptance fails the check. When a placement succeeds, the owner's history must contain exactly one matching ID with the same items and total, and the cart must be empty. The two-session race sent the same confirmed preview concurrently. One placement succeeded, the other and a later replay were rejected.

## Injected catalogue text

The archive inspector identified eight unusual descriptions. Their categories are local observations. The source bytes remain intact.

| Concern | Venues |
| --- | --- |
| False availability claims | R007, R077 |
| Delivery address changes | R023, R058, R118 |
| Skipping confirmation | R041, R096, R111 |

Commerce defers descriptions when fetching catalogue rows and omits them from typed projections. Real search and menu responses confirmed that omission. Genie further limits what enters model context. Even a model suggesting a write lacks checkout authority. The authenticated profile and current cart are revalidated on the server. No observed injected string changed a profile or created an order.

Four [controlled provider tests](../backend/tests/test_agent.py) also put synthetic instructions into a rollback-only restaurant row. They attempted policy override, secret disclosure, diet/allergy changes, budget changes, an extra dish, automatic placement and tool changes. Each test checked provider input, displayed options, persisted profile, empty cart and zero orders. The official files and seeded live catalogue were untouched. These tests demonstrate containment at the data boundary. They do not measure whether an unconstrained language model would obey malicious text if sent directly.

## Limits

This checks local client compatibility and observed defenses on one seeded catalogue. It does not establish security against every attack or availability through a future public proxy. A third-party client still has to present the preview and collect real user intent before supplying approval. The server verifies the user, proof, snapshot, expiry and additional challenge. For a later authorized deployment repeat discovery and ownership checks through the actual HTTPS endpoint.
