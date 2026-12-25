# Genie chat API

These are implemented project choices. The organizer specifies the evaluator and MCP contract separately in [the main contract](API_CONTRACT.md). All paths below use `Authorization: Bearer <access_token>`. Development and test environments also accept an evaluator bearer for simulation. Production chat requires a member. Supply JSON for request bodies. Unknown fields are rejected.

## Operations

Use `/api/chat/conversations` as the base. IDs are UUIDs. Titles are trimmed strings of 1–90 characters. Example identifiers below are illustrative.

| Method and suffix | Input | Success |
| --- | --- | --- |
| POST base | `{}` or `{"title":"Lunch"}` | 201 conversation summary. Default title is New conversation |
| GET base | `?offset=0&limit=20` | 200 array of owned summaries, most recently updated first |
| GET `/{cid}` | Optional `?before=5&limit=20` | 200 summary plus current `state` and `runs`. Fetch the newest rows before the exclusive sequence and return that page oldest first |
| PATCH `/{cid}` | `{"title":"Dinner"}` | 200 updated summary |
| POST `/{cid}/messages` | Turn | 200 answer with all events |
| POST `/{cid}/stream` | Same turn | 200 `text/event-stream` from the same executor |
| GET `/{cid}/orders/{order_id}/stream` | No body | 200 status change stream for a referenced order in this conversation |

Both pagination limits default to 20 and accept 1–50. There is no delete endpoint. A summary looks like this.

```json
{"conversation_id":"11111111-1111-4111-8111-111111111111","title":"Lunch","updated_at":"2026-12-23T10:00:00Z","sequence":0}
```

History adds `state` and `runs`. Each run has `sequence`, `created_at`, `event_id`, `run_id`, `message` and `response`. A null response indicates an incomplete turn. The latest top-level state includes shopping stage, active limits, displayed options, focus, selected restaurant, recent order IDs and prompt when present. Treat keys beyond `stage` as optional. A historical prompt is never proof of current eligibility.

## Submit and approve

Each user turn needs a fresh client UUID and a trimmed 1–1,800 character message. Send this to either POST endpoint.

```json
{"event_id":"22222222-2222-4222-8222-222222222222","message":"Place my order"}
```

The JSON answer contains `conversation_id`, `run_id`, `event_id`, `message` (assembled reply), `state`, `events` and `metrics`. On checkout render the `order_preview` data and then the prompt. The public `state.prompt` and the approval event's `data` have this shape.

```json
{"prompt_id":"33333333-3333-4333-8333-333333333333","stage":"AWAITING_APPROVAL","total":343,"expires_at":"2026-12-23T10:05:00Z","source_event_id":"22222222-2222-4222-8222-222222222222","profile_version":1}
```

The added `profile_version` is the saved profile revision used for this quote. The web app asks for a fresh preview if it is absent or has changed.

Only after the user approves the displayed quote, submit a new turn referencing that public UUID. A typed affirmative reply also needs the reference.

```json
{"event_id":"44444444-4444-4444-8444-444444444444","message":"Yes, confirm this order","reply_to_prompt_id":"33333333-3333-4333-8333-333333333333"}
```

At ₹2,000 one approval is sufficient. Above ₹2,000 display the new `additional_approval_required` prompt, stage `AWAITING_ADDITIONAL_APPROVAL`. Wait for a distinct decision using a fresh event UUID and that new prompt UUID. Never synthesize a second turn. The original expiry still applies. “No”, an unrelated message or a change retires the prompt. Checkout again after invalidation. Neither confirmation credential is part of the public chat contract.

## Stream frames

Sequences start at 1 within each run. The SSE event name matches `type`. Times are UTC. Each frame ends with a blank line.

```text
event: tool_completed
data: {"type":"tool_completed","run_id":"55555555-5555-4555-8555-555555555555","conversation_id":"11111111-1111-4111-8111-111111111111","sequence":3,"timestamp":"2026-12-23T10:00:04Z","data":{"tool":"view_cart","arguments":{},"index":1,"status":"completed","duration_ms":120.5,"result":{"total":343,"lines":1}}}

```

The above duration illustrates the shape. See [observed timings](PHASE_5A_REPORT.md) for measurements. Event `data` is an object. The content of each object follows the table.

| Event | Data |
| --- | --- |
| `message_started` | `event_id` |
| `tool_started` | `tool`, safe `arguments`, one-based `index` and `status: started` |
| `tool_completed` | Same fields with completed status, `duration_ms` and `result`. Examples include counts, line count and total, receipt status or challenge state |
| `tool_failed` | Same trace with failed status, duration and `error_code` |
| `recommendation` | Dish fields including `id`, `restaurant_id`, `name`, `price`, `rating`, dietary tags, spice, `distance_km` and ETA, plus `restaurant` name, `cuisine`, `city`, `approximate_location` and `profile_version`. Older saved suggestions can lack the last three fields. Open the menu for current values after a profile change. |
| `assistant_delta` | `text` to append verbatim, including line breaks. Direct responses can fit in one delta |
| `cart` | Current cart object including `items`, `version`, `total`, `eta_minutes`, `limits` and `blocked_by` |
| `order_preview` | Safe preview with `cart`, `restaurant`, `destination_summary`, `guardrails_passed`, `expires_at` and `requires_additional_confirmation` |
| `approval_required`, `additional_approval_required` | New public prompt as shown above |
| `order_placed`, `order_status` | Order object with ID, receipt items, status, amount, ETA, timestamps, `can_cancel` and status `events` |
| `error` | Safe `code`, `message`, `retryable` and optional `retry_after_seconds` |
| `metrics` | Run measurements below |
| `done` | `outcome`. Success, refusal and failure all end the stream |

A chat stream normally begins with `message_started` and ends with `metrics` then `done`. Progress can precede the first text. A final save failure can add `error` and override the outcome with `SAVE_UNCERTAIN`. Trust the terminal outcome. The separate order subscription only emits changed `order_status` objects, optional `error` and `done`. It polls through MCP at ten-second intervals, ends on DELIVERED, CANCELLED, disconnect, error or the 200-second default deadline, and can be reopened for a fresh snapshot. A stream can end without a final frame on network interruption.

## Account and availability extensions

The composer sends reviewed speech transcripts as ordinary text. An exact supported Hinglish assent uses the same `reply_to_prompt_id` as English. Voice cannot submit automatically. [Memory](PREFERENCE_MEMORY.md) is account-scoped. Read and edit it at `/api/me/memory` with a member bearer. Chat outcomes include `memory_saved`, `memory_summary` and `memory_cleared`. Metrics can include `language`, `memory`, `meal` and `fallback`. Check [provider status](PROVIDER_RELIABILITY.md) at `GET /api/genie/status`. A cooldown short-circuit costs zero provider calls.

## Measurements

`run_id` and `model` identify the run and configured model. `llm_requests` counts attempted provider requests. `tool_calls` counts attempted MCP calls including retries, excluding initialization and discovery. `successful_tools` and `failed_tools` split that count. `tools` stores ordered, safe terminal traces. `duration_ms` measures agent execution including discovery. `first_content_ms` is time to the first assistant text from that same start. API persistence and client transport add latency. The verifier independently measures client time.

`input_tokens` and `output_tokens` sum reported provider counts only when complete. Null means unmeasured or unused. `estimated_cost_usd` is null without verified pricing. `guardrail_attempts` and `guardrails_prevented` count recognized denials in the executor. They are diagnostic counters. M6 still needs independent correctness checks. `outcome` records the result, such as `recommended`, `cart_updated`, `clarification`, `awaiting_approval`, `awaiting_additional_approval`, `placed`, `no_match` or an error code.

## Errors and recovery

Before dispatch, HTTP failures use the common JSON envelope. Expect 401 for bearer problems, 404 for foreign or unknown conversations, 422 for invalid inputs, 409 for duplicate conflicts or an active turn, 429 for throttling and 503 for service problems. Example from the reservation logic follows.

```json
{"ok":false,"error":{"code":"CHAT_BUSY","message":"Wait for the previous message to finish.","retryable":false}}
```

After acceptance, inspect the outcome and `error` events even on HTTP 200. Business denials such as `ALLERGEN_CONFLICT`, `DIET_CONFLICT`, `SPICE_CONFLICT` and `BUDGET_EXCEEDED` need a different choice. `APPROVAL_REQUIRED`, `PREVIEW_CHANGED` and `PREVIEW_EXPIRED` require a new preview. `RATE_LIMITED`, `PROVIDER_TIMEOUT` and `MCP_TIMEOUT` may permit a later safe read. An ambiguous write is never retried automatically.

For interrupted delivery, reuse the identical body and UUID. A completed turn replays its answer or frames. An unfinished event returns `RUN_PENDING`. A changed body using that UUID yields `EVENT_CONFLICT`. A competing event can return `CHAT_BUSY`. Read history first. For `MUTATION_UNCERTAIN` or `SAVE_UNCERTAIN` inspect the live cart and order history before a fresh user action. Do not auto-submit approvals. See [React integration](FRONTEND_INTEGRATION.md).
