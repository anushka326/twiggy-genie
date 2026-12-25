# Provider reliability and recovery

The [Phase 6A evidence](EVALUATION_FAILURE_ANALYSIS.md) distinguishes five provider failures from one missing venue. ID 2 timed out, 5 reported provider unavailability, 23 and 37 returned invalid model responses and 38 hit the rate limit. The observed 864-second delay was too long for another interactive attempt. These redacted outcomes cannot prove which malformed field or upstream incident caused a particular response. No raw provider bodies were retained for diagnosis.

## Request budget

The server constructs a shared [Groq adapter](../backend/app/agent/provider.py). The configured default is `LLM_PROVIDER=groq`, `GROQ_MODEL=openai/gpt-oss-120b` and server-only `GROQ_API_KEY`. The stream interface permits another adapter later. No second verified tool-calling model or automatic paid failover is configured. Manual commerce and supported deterministic chat routes remain usable when Groq is unavailable and the API, MCP and database are healthy.

| Signal | Public classification and action |
| --- | --- |
| HTTP 429 | `RATE_LIMITED`. Parse Retry-After seconds or HTTP date. Default 60 seconds if absent or malformed |
| 401 or 403 upstream | `PROVIDER_AUTH`. Pause for 300 seconds. Check server configuration privately |
| 413 or recognized context error | `CONTEXT_LIMIT`. Shorten the request or start a new chat |
| 400 or 422 | Recognized tool-generation failure becomes `INVALID_MODEL_RESPONSE`, other request problems `PROVIDER_REQUEST` |
| 5xx | `PROVIDER_UNAVAILABLE`. Respect an advertised wait, otherwise at most one transient retry |
| Timeout or transport error | `PROVIDER_TIMEOUT` or `PROVIDER_NETWORK`. A whole-turn timeout is separately `AGENT_TIMEOUT` |
| Missing finish, malformed stream, empty result | `INVALID_MODEL_RESPONSE`. Retry once only before output and tools on discovery |
| Invalid tool JSON or schema, unapproved action | `INVALID_ARGUMENTS` or `UNAUTHORIZED_ACTION`. Do not execute or replay |
| Application, MCP or uncertainty | `AGENT_ERROR`, `MCP_UNAVAILABLE` or `MUTATION_UNCERTAIN`. Inspect saved state and reconcile before any new change |

The [loop](../backend/app/agent/engine.py) caps each planning call at two attempts, with jitter and no inline wait above five seconds. Default ceilings are six iterations, ten tool calls and 90 seconds per turn. A retry requires no emitted model text or collected call from that attempt. It never replays the MCP mutation. Reads have a separate bounded transport retry. Edits use a run-specific request ID and exit the loop. Checkout is coordinated outside the model. On failure a pending prompt is invalidated. Request a fresh preview and inspect Orders if uncertain. No automatic resubmission on reconnect.

A monotonic deadline blocks requests across users of one process. A shorter response cannot shorten an active wait. In-flight calls may already exist. Separate workers would need coordinated quota management. Authenticated `GET /api/genie/status` returns only `state` (available, cooldown or unavailable) and `retry_after_seconds`. Available means no known block, with no proactive quota probe. The frontend refreshes about once a minute and after errors. See [Groq rate limits](https://console.groq.com/docs/rate-limits).

## Recovery evidence

| Official IDs | First targeted run `20261225T091118Z-live-f37154` | Focused follow-up `20261225T092633Z-live-3c808a` |
| --- | --- | --- |
| 2 | PASS, recommendation through preview | Unchanged run, no second sample |
| 5 | Invalid response after an empty search | NEEDS_REVIEW, no eligible match. Two model calls, one search |
| 23 | Two invalid responses | PASS, first response invalid, one retry succeeded, three model requests overall |
| 37 | Two invalid responses | PASS, two invalid responses then direct filtered MCP discovery. No successful model answer |
| 38 | PASS, verified no match | No second sample |

Both targeted runs recorded zero observed violations. The harness returns a nonzero exit on unresolved cases. They are separate samples. The earlier full 34/40 stays the published historical result.

The first pass motivated two narrow recovery paths. For a read with no partial answer, a malformed follow-up after an empty MCP result can report that search. After exhausted invalid responses before any call, a request made entirely of recognized diet or exclusion filters can use one direct search. Unresolved dish names and edits are excluded. Both cases expose a fallback label in metrics and explain the direct check. [Regression tests](../backend/tests/test_provider_reliability.py) exercise both, including refusal to silently drop a named dish. The first path was verified deterministically. Live ID 5 returned normally on the second run.

Use the mocked 429 test to rehearse an outage without spending quota. On a real limit stop live runs until the indicated time. Manual Discover, cart, order history, tracking, approved checkout, repeat and supported mixed-language operations use the real services. None can infer consent from a provider error.
