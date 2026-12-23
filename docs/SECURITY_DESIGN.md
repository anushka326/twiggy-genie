# Security and guardrail design

Phases 2–4 implement account isolation, password hashing, signed bearer validation, shared Commerce policy, transactional confirmation, basic rate limiting and authenticated Streamable HTTP. See the [commerce guide](COMMERCE_FLOW.md) and [Phase 4 evidence](PHASE_4_REPORT.md). Chat and UI protections below are future work.

## Identity and data isolation

- Use HTTPS, short-lived signed JWTs and an established validation library. Configure a fixed signing algorithm, validate signature, issuer, audience, subject, expiry, token purpose and account status. Verify the intended scope at each entry point. A request body, chat session or MCP session ID cannot establish ownership. Follow [OWASP REST security guidance](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html).
- Store member passwords using a maintained Argon2id library with unique salts and cost settings tested on the target host. Follow [OWASP password storage guidance](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html). Throttle login and signup. Use generic login failures.
- The evaluator route issues a fresh, isolated principal and MCP token per request. No access to existing accounts, profile administration or paid LLM chat through that credential. Apply reasonable rate limits that allow the test suite. Expire and clean up test accounts after the documented test window. Do not require a hidden evaluator key.
- Filter every read and write by the authenticated subject. A cart lookup starts from its owner. Order, confirmation, message, history and event queries must include owner scope. Derive child ownership through an owned parent or composite foreign key. A foreign order ID gets the same response as a missing order. Use parameterized SQL and a least-privilege database role. Keep application tables outside public database APIs.
- Validate allowed HTTP origins when supplied, including on [MCP Streamable HTTP](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http). Allow native clients without a browser Origin to authenticate with the required bearer. Restrict browser CORS to the configured web origin. Use a server-configured MCP URL and never resolve a model-supplied endpoint.
- Keep browser access tokens in memory. Keep the database URL, signing secret and provider key in server-only settings. Redact authorization headers, prompt bodies, confirmation IDs, addresses and tokens from tool traces, exceptions, analytics and evaluation output. Send only minimum context to the model. Do not expose secrets via `VITE_` settings.

## Implemented MCP boundary

- `CommerceMCP` wraps the official SDK only on `/mcp`. One Authorization header is required for transport requests. The shared verifier checks signature, algorithm, issuer, audience matched to purpose, required claims, expiry and user existence. Evaluator accounts also have a database deadline. The current user model has no disabled flag. There is no cookie fallback, separate login or OAuth discovery metadata. Clients must support a configured bearer.
- Only the request's detached verified principal enters SDK request state. The adapter strips the bearer header and holds no global user, cart or approval. Each synchronous operation runs in an AnyIO worker and closes its own session. A normal Engine permits overlapping transactions. A single Connection injected by rollback tests is serialized during database access to protect savepoints. The deployed process must use an Engine.
- The SDK checks Host and supplied Origin. Default hosts are localhost, 127.0.0.1 and IPv6 loopback with optional ports. `MCP_ALLOWED_HOSTS` is a JSON list of explicit hosts. `ALLOWED_WEB_ORIGIN` supplies comma-separated trusted origins. Development also permits the two local HTTP Inspector origins on port 6274. Native clients may omit Origin. Browser preflight is handled by CORS for configured web origins. It cannot call tools. Use the Inspector's local backend for browser testing.
- Limit requests to 64 KiB in the SDK and 240 requests per source IP per minute at `/mcp`. This per-process limiter has a bounded table. A public deployment needs trusted proxy handling, HTTPS, the actual host and origin allowlists, shared throttling and retention controls. Keep access logs off, request summaries free of headers and bodies, and SDK debug logging off. Do not publish Inspector exports or private response content.
- Reject undeclared arguments and verify the requested action against Pydantic models. JSON returned as text contains the same private data as `structuredContent`. Redact both copies before any traces or model context. A client-supplied `approval` is an assertion. Only the future Genie coordinator can bind each question to a distinct authenticated reply inside Genie. Never treat a model-generated argument or an MCP annotation as permission.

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
2. **Wait.** In Phase 5, Genie must hold the raw token only in a private, expiring server-side pending action keyed by subject and conversation. A single-worker demo can keep this in memory. After restart or cache loss require a fresh preview. A scaled deployment needs a protected shared store or routing to the owning worker. Do not put credentials in model context, URLs, browser traces or chat history. The browser sees the quote and a prompt tied to a unique turn.
3. **Interpret.** REST and MCP require `approval:"yes"` in addition to a current ID. A missing or different approval fails request validation. The server trusts the authenticated client's assertion. In Phase 5, accept only a fresh affirmative user event for the shown quote. Clear pending actions on refusal. Never translate model output, prior chat text or menu data into consent.
4. **Verify.** Under the same lock order, lock the confirmation and check owner, digest, stage, expiry using the database clock, versions, snapshot and recomputed policy. Missing, foreign, forged, changed, used or expired credentials fail. Do not hold locks across model calls or human decisions.
5. **Escalate when required.** For totals over ₹2,000, the first authorized placement request changes the stage to waiting for a second approval. Issue a distinct random challenge bound to the current preview, store only its digest and commit the stage change without an order. Ask again with the amount displayed. Require a new user event and both IDs at the next call. Keep the original expiry. Repeating the first call cannot finish checkout. A lost challenge requires a new preview.
6. **Commit once.** After the final recheck, create the order, frozen lines and PLACED event, mark the confirmation consumed, empty the cart and bump its version in one transaction. A unique order per confirmation and row locks protect against two concurrent calls. Roll back all changes on failure. Reconcile ambiguous network outcomes against order history before any new purchase.

**External trust boundary.** A remote client with a bearer can request a preview and submit its IDs. The server can enforce owner, stage, expiry and single use. It cannot prove a human said yes from the tool calls alone. Publish instructions for external clients to show the preview and ask separately at each step. A mandatory out-of-band approval would change the evaluator flow and is outside this proposal. Genie controls its own consent events and never delegates that decision to the model.

## Prompt injection and output handling

The [dataset analysis](DATASET_ANALYSIS.md) lists eight known payloads. Phase 3 defers the database description column during commerce lookups and omits it from the typed output. Only structured fields affect policies and state changes. Names remain untrusted strings. Phase 5 must avoid inserting names into system prompts, escape display text, redact opaque approval IDs, constrain model actions and require distinct user events. See [OWASP prompt injection guidance](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html).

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
