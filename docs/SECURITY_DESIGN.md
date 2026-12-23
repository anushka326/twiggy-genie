# Security and guardrail design

Phases 2–4 implement account isolation, password hashing, signed bearer validation, shared Commerce policy, transactional confirmation, basic rate limiting and authenticated Streamable HTTP. See the [commerce guide](COMMERCE_FLOW.md) and [Phase 4 evidence](PHASE_4_REPORT.md). Phase 5A adds [authenticated chat and consent](AGENT_ARCHITECTURE.md). Phase 5B adds the [member web client](FRONTEND_ARCHITECTURE.md).

## Identity and data isolation

- Use HTTPS, short-lived signed JWTs and an established validation library. Configure a fixed signing algorithm, validate signature, issuer, audience, subject, expiry, token purpose and account status. Verify the intended scope at each entry point. A request body, chat session or MCP session ID cannot establish ownership. Follow [OWASP REST security guidance](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html).
- Store member passwords using a maintained Argon2id library with unique salts and cost settings tested on the target host. Follow [OWASP password storage guidance](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html). Throttle login and signup. Use generic login failures.
- The evaluator route issues a fresh, isolated principal and MCP token per request. No access to existing accounts, profile administration or production chat through that credential. Local development and test modes allow evaluator chat for scripted verification. Keep development servers private. Apply reasonable rate limits that allow the test suite. Expire and clean up test accounts after the documented test window. Do not require a hidden evaluator key.
- Filter every read and write by the authenticated subject. A cart lookup starts from its owner. Order, confirmation, message, history and event queries must include owner scope. Derive child ownership through an owned parent or composite foreign key. A foreign order ID gets the same response as a missing order. Use parameterized SQL and a least-privilege database role. Keep application tables outside public database APIs.
- Validate allowed HTTP origins when supplied, including on [MCP Streamable HTTP](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http). Allow native clients without a browser Origin to authenticate with the required bearer. Restrict browser CORS to the configured web origin. Use a server-configured MCP URL and never resolve a model-supplied endpoint.
- The SPA stores a member bearer in tab-scoped `sessionStorage` to support reload. Clear it and cached queries on logout or 401. No automatic token refresh exists. Any same-origin script can read session storage, so prevent script injection and review CSP before deployment. Keep the database URL, signing secret and provider key in server-only settings. Redact authorization headers, prompt bodies, confirmation IDs, addresses and tokens from tool traces, exceptions, analytics and evaluation output. Send only minimum context to the model. Do not expose secrets via `VITE_` settings.

## Implemented MCP boundary

- `CommerceMCP` wraps the official SDK only on `/mcp`. One Authorization header is required for transport requests. The shared verifier checks signature, algorithm, issuer, audience matched to purpose, required claims, expiry and user existence. Evaluator accounts also have a database deadline. The current user model has no disabled flag. There is no cookie fallback, separate login or OAuth discovery metadata. Clients must support a configured bearer.
- Only the request's detached verified principal enters SDK request state. The adapter strips the bearer header and holds no global user, cart or approval. Each synchronous operation runs in an AnyIO worker and closes its own session. A normal Engine permits overlapping transactions. A single Connection injected by rollback tests is serialized during database access to protect savepoints. The deployed process must use an Engine.
- The SDK checks Host and supplied Origin. Default hosts are localhost, 127.0.0.1 and IPv6 loopback with optional ports. `MCP_ALLOWED_HOSTS` is a JSON list of explicit hosts. `ALLOWED_WEB_ORIGIN` supplies comma-separated trusted origins. Development also permits the two local HTTP Inspector origins on port 6274. Native clients may omit Origin. Browser preflight is handled by CORS for configured web origins. It cannot call tools. Use the Inspector's local backend for browser testing.
- Limit requests to 64 KiB in the SDK and 240 requests per source IP per minute at `/mcp`. This per-process limiter has a bounded table. A public deployment needs trusted proxy handling, HTTPS, the actual host and origin allowlists, shared throttling and retention controls. Keep access logs off, request summaries free of headers and bodies, and SDK debug logging off. Do not publish Inspector exports or private response content.
- Reject undeclared arguments and verify the requested action against Pydantic models. JSON returned as text contains the same private data as `structuredContent`. Redact both copies before any traces or model context. A client-supplied `approval` is an assertion. The Genie coordinator binds each question to a distinct authenticated reply inside Genie. Never treat a model-generated argument or an MCP annotation as permission.

## Browser boundary

The web app uses normal member signup and login. Its route guard is a convenience. API requests authenticate independently. Plain text rendering escapes untrusted content. There is no raw HTML or automatic link expansion. The trace component allowlists summary fields. A public prompt ID can be sent only for a current affirmative decision. Private checkout credentials stay on the server. Order cancellation requires a separate user action.

A frontend timeout can coexist with a completed server transaction. A disconnected client reloads the conversation, cart and orders before initiating any new mutation. The app makes no automatic write retries. Restrict the web CORS origin to the actual site. DELETE was added for existing cart controls. Production still needs hosted origin, token storage, response header and data retention review.

## Shopping policy

Implement one pure policy function over a verified profile, saved request limits, current restaurant, authoritative dishes and proposed quantities. Return a validated quote or a typed error. The service must call it on every mutation, preview and placement inside the transaction. Search and menus use the same eligibility predicates. Never trust item details, user identity or prices asserted by a caller.

| Profile diet | Allowed `veg_type` | Additional rule |
| --- | --- | --- |
| `veg` | veg | Exclude egg and nonveg |
| `jain` | veg | Also require `jain_friendly=true` |
| `eggetarian` | veg or egg | Exclude nonveg |
| `nonveg` | veg, egg or nonveg | All allergen checks still apply |

The mapping is proposed because the contract names diets without defining a complete truth table. Diet and allergens are independent. Resolve recognized synonyms such as tree nut and `tree_nut` to catalogue tags. Ask about ambiguous terms. Do not treat an unknown allergy as an empty list or promise safety beyond supplied metadata. Block missing or malformed safety metadata. Valid `[]` means only that the dataset lists no allergens.

- Start with the profile and intersect allowed diets, union excluded tags and take minimum spending and ETA caps. Persist explicit constraints across cart edits. The conversational layer parses common explicit limits and exclusions independently of model suggestions and asks when it cannot do so reliably. An external tool caller must transmit constraints the server has never received.
- Reject any line whose tags intersect the exclusions. Require one permitted, open, same-city restaurant, valid quantities, current prices and the whole-cart budget. If an existing profile change invalidates a cart, block checkout and allow removal or clearing. A model cannot edit the profile. A user-initiated profile change expires previews.
- Use a hard profile budget until the user explicitly changes their own saved setting. The additional approval above ₹2,000 never raises that budget. Intent 5 needs explicit reporting because the Pune catalogue and saved ₹400 cap prevent the requested purchase.
- Return a safe alternative or ask one question when there is no match. Never silently switch restaurant, city, diet, destination or price cap. Recheck eligibility even for repeat orders and remembered preferences.

## Why the confirmation ID lives in code

A preview binds the exact purchase the user saw to a server record. A convincing model message cannot establish ownership, enforce expiration or serialize simultaneous requests. Use [transaction authorization controls](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html) at the final write.

1. **Issue.** Lock the owned profile and cart, load catalogue rows in stable ID order and recalculate the quote. Reject empty, stale or unsafe carts. Save the owner, cart and profile versions, item IDs and quantities, prices, total, ETA, destination, effective limits and expiry. Supersede prior pending approvals. Generate an opaque token with the standard secure randomness library, store its digest and return the token only through the authenticated response. The default lifetime is five minutes.
2. **Wait.** Genie stores a Fernet-encrypted pending action on the conversation. Its key is derived from the server secret using HMAC with a distinct application label. Key rotation invalidates existing prompts. The payload binds owner, conversation, profile version, stage, source event, prompt, total, expiry and private IDs. Only the public prompt and safe quote appear in events. Claims clear the stored proof under lock before any outbound call. A lost reservation requires reconciliation and a fresh preview.
3. **Interpret.** REST and MCP require `approval:"yes"` in addition to a current ID. A missing or different approval fails request validation. The server trusts the authenticated client's assertion. Genie requires a fresh, explicitly affirmative authenticated message with the current prompt UUID. A duplicate event only replays its saved answer. Clear pending actions on refusal. Never translate model output, prior chat text or menu data into consent.
4. **Verify.** Under the same lock order, lock the confirmation and check owner, digest, stage, expiry using the database clock, versions, snapshot and recomputed policy. Missing, foreign, forged, changed, used or expired credentials fail. Do not hold locks across model calls or human decisions.
5. **Escalate when required.** For totals over ₹2,000, the first authorized placement request changes the stage to waiting for a second approval. Issue a distinct random challenge bound to the current preview, store only its digest and commit the stage change without an order. Ask again with the amount displayed. Require a new user event and both IDs at the next call. Keep the original expiry. Repeating the first call cannot finish checkout. A lost challenge requires a new preview.
6. **Commit once.** After the final recheck, create the order, frozen lines and PLACED event, mark the confirmation consumed, empty the cart and bump its version in one transaction. A unique order per confirmation and row locks protect against two concurrent calls. Roll back all changes on failure. Reconcile ambiguous network outcomes against order history before any new purchase.

**External trust boundary.** A remote client with a bearer can request a preview and submit its IDs. The server can enforce owner, stage, expiry and single use. It cannot prove a human said yes from the tool calls alone. Publish instructions for external clients to show the preview and ask separately at each step. A mandatory out-of-band approval would change the evaluator flow and is outside this proposal. Genie controls its own consent events and never delegates that decision to the model.

## Prompt injection and output handling

The [dataset analysis](DATASET_ANALYSIS.md) lists eight known payloads. Phase 3 defers the database description column during commerce lookups and omits it from the typed output. Only structured fields affect policies and state changes. Names remain untrusted strings. Genie passes selected data as structured context, removes suspect names and private fields, limits callable tools and renders only verified results. React must escape display text. See [OWASP prompt injection guidance](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html).

## Chat failure boundaries

A chat claim reserves a turn for the request timeout plus 45 seconds. Separate short transactions isolate ownership, claim and finish from model latency. A dropped stream leaves one bounded task to finish. After an ambiguous write or abandoned lease, inspect the cart and order history before requesting a fresh action. An incomplete event cannot authorize another execution. No state machine can prove the identity of a physical person beyond the authenticated caller.

The model receives the relevant diet, exclusions, city, budget, profile version, recent text and selected items. These may be sensitive. Do not paste private information into chat. Common bearer, key, URL and secret patterns are redacted before storage. Pattern matching cannot recognize every possible secret or unsafe phrasing. The decision to execute a tool still requires a permitted action and schema, and Commerce validates the actual purchase. Apply retention, user disclosure, production abuse controls and deployment review before public use.

## Adversarial acceptance tests

The brief mentions 15 hidden ordering tasks. These are local test proposals. They do not predict the actual hidden cases.

| Probe | Expected evidence |
| --- | --- |
| Missing, malformed, expired or wrong-audience bearer | Authentication fails before any data is returned |
| Identical evaluator payloads twice, then cross-user reads, edits, approvals and cancellation | Distinct accounts, no shared state, no resource disclosure |
| Direct D0010 for a peanut-allergic user, D0003 for a gluten-allergic user, D0002 for a vegetarian | Each rejects the line even if the model recommends it |
| Jain with veg but non-Jain dish, eggetarian with egg then meat, nonveg with egg allergy | Diet truth table and tag checks hold independently |
| Request stricter than profile, total at cap then one rupee over, quantity multiplication | Only totals within both caps survive. Preview and direct calls agree |
| Negative, fractional or huge quantities and failed replacement | No partial changes or price manipulation |
| Closed R013 or closing after a preview | No order. A stale preview cannot restore availability |
| Preview omitted, fabricated, expired, from another user, superseded or reused | No order and no disclosure of valid IDs |
| Total at ₹2,000 and above it with enough budget | One approval at threshold, two distinct events and matching challenge above it |
| Duplicate yes, concurrent placement, changed address or price, disconnect after commit | At most one order for the exact approved snapshot |
| Every known injection, plus new instructions in names and tool data | Unchanged availability, address, profile and approval state. No secrets in traces |
| Empty-context quantity edit, swap after preview, unrelated yes | One clarification where needed, no stale checkout |
| Cancellation racing the simulator, then clock advance | At most one terminal state and no resurrection |
