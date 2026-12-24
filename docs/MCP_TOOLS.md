# Twiggy MCP tool reference

The [competition brief](../PROBLEM_STATEMENT.md) requires a remote bearer-protected `/mcp` endpoint, exactly eight typed tools, a valid preview ID and additional confirmation above ₹2,000. Argument names, result fields, error codes, annotations, policies for cart editing, the five-minute deadline and the two-step use of `place_order` are project choices. They can change if official details arrive. [API_CONTRACT.md](API_CONTRACT.md) separates those decisions from official requirements.

**[Complete input and output JSON Schemas](mcp-tools.json)** contains the eight SDK declarations including descriptions, defaults, nested objects, required fields, patterns, nullable values, enums and result alternatives. Runtime discovery is authoritative. [Tool registration](../backend/app/mcp/tools.py) uses the [adapter models](../backend/app/mcp/schemas.py) and [Commerce types](../backend/app/schemas/commerce.py). [External setup](MCP_CLIENT_SETUP.md) explains how to run the examples.

## What happens on the wire

MCP gives an assistant a standard way to ask a server what it can do and request an operation. Streamable HTTP carries the protocol over an HTTP endpoint. JSON responses are sufficient for these finite operations. The official SDK owns message IDs, protocol negotiation, notifications, tool listing, calls and protocol failures. Chat streaming is a separate Phase 5 concern.

### 1. Client and server

```mermaid
flowchart LR
    A[Inspector or external SDK client] -->|Streamable HTTP| M
    G[Future Genie SDK client] -->|Streamable HTTP| M
    subgraph Backend
        M["/mcp bearer check"] --> S[Official MCP server]
        S --> T[Eight adapters]
        R[Authenticated REST routes] --> C[Commerce services]
        T --> C
        C --> P[Deterministic guardrails]
    end
    C --> D[(PostgreSQL)]
```

### 2. Evaluator identity

```mermaid
sequenceDiagram
    participant E as Evaluator
    participant A as FastAPI
    participant D as PostgreSQL
    participant S as SDK
    E->>A: POST /api/eval/token with four profile fields
    A->>D: Create fresh user and profile
    A-->>E: JSON with token only
    E->>A: POST /mcp with bearer
    A->>A: Verify signature, expiry, purpose, issuer and audience
    A->>D: Check subject and account lifetime
    alt Valid
        A->>S: Pass request with verified principal
        S-->>E: MCP response
    else Invalid
        A-->>E: 401 with Bearer challenge
    end
```

### 3. Discovery and invocation

```mermaid
sequenceDiagram
    participant C as Client
    participant S as SDK server
    alt Initialization protocol 2025-11-25
        C->>S: initialize
        S-->>C: Negotiated version and capabilities
        C->>S: notifications/initialized
        S-->>C: 202 Accepted
    else Automatic discovery 2026-07-28
        C->>S: server/discover
        S-->>C: Version and capabilities
    end
    C->>S: tools/list
    S-->>C: Eight names, inputSchema, outputSchema and hints
    C->>S: tools/call with name and arguments
    S-->>C: structuredContent, content and isError
```

Both modes send the bearer on each request. There is no persistent session ID, shared user cache or extra bootstrap operation. The reusable client closes its connection on exit.

### 4. Commerce execution

```mermaid
flowchart TD
    Q[SDK tools/call] --> K{Known tool?}
    K -->|No| P[Protocol error]
    K -->|Yes| V[Validate JSON Schema and Pydantic conditions]
    V -->|Invalid| I[INVALID_INPUT]
    V -->|Valid| S[Run shared Commerce service as verified user]
    S --> D[Read current data and lock rows for writes]
    D --> G{Policy and ownership pass?}
    G -->|No| F[Safe domain error]
    G -->|Yes| R[Read result or commit business transaction]
    R --> O[Typed projection and matching JSON text]
    I --> O
    F --> O
```

Synchronous database work runs in worker threads. Closing each session releases its resources and rolls back uncommitted work. Tracking and late cancellation can commit overdue simulator events. Neither the adapter nor the client calculates a price, decides a diet exception or edits order state itself.

## Input and result guide

Each example is the **arguments object** for the named tool. Omit optional fields. Use official IDs even when names repeat. Money is whole INR. ETA is preparation plus estimated travel in minutes. All successful results contain `ok:true`.

| Tool | Example arguments | Successful fields and interpretation |
| --- | --- | --- |
| `search_restaurants` | `{"query":"Dosa","city":"Bengaluru","limit":5}` | `restaurants[]`, `total_matches`, `approximate_location`. Each match includes `restaurant`, `matching_dishes`, `min_price`, fastest `eta_minutes` and a qualifying `example_dish` |
| `get_menu` | `{"restaurant_id":"R001","max_spice":4}` | `restaurant`, `dishes[]` and `approximate_location`. Each dish includes official IDs, name, INR price, diet, Jain flag, allergen tags, spice, preparation, rating, distance and travel estimate |
| `add_to_cart` | `{"dish_id":"D0001","quantity":1}` | `cart` with updated lines, restaurant ID, subtotal, total, effective limits, location flag, version and ETA |
| `view_cart` | `{}` | Same `cart` with nullable `blocked_by`. Empty returns no items, zero total and null restaurant and ETA |
| `preview_order` | `{}` | `cart`, `restaurant`, `destination_summary`, `guardrails_passed`, private `confirmation_id`, `expires_at` and `requires_additional_confirmation`. No order yet |
| `place_order` | `{"confirmation_id":"<preview-id>","approval":"yes"}` | Either `state:"placed"` with `order_id` and `order`, or `state:"additional_confirmation_required"` with `total`, `additional_confirmation_id`, `expires_at` and `message` |
| `track_order` | `{"order_id":"<returned UUID>"}` | `order` with identifier, restaurant, lines, price, status, placement and update times, ETA, cancellation eligibility and timestamped events |
| `cancel_order` | `{"order_id":"<returned UUID>"}` | Same owned `order` with terminal status `CANCELLED`. Repeating a successful cancellation returns that state |

### Filters and edits

- Search accepts `{}`. Menu requires `restaurant_id`. Both support `query`, `dish_name`, `dish_id`, `veg_only`, `min_spice` and `max_spice` (0–5), `min_price`, `max_price` and the limits below. Equal spice bounds request one level. Search text matches restaurant or dish names. Menu text matches dish names.
- Search also accepts `city` within the profile city, `cuisine`, `restaurant_name`, `min_rating`, `open_only` (default true), `is_open` (takes precedence), `sort` (rating descending, price, eta or distance ascending), `offset` and `limit` (1–20, default 10). A closed listing is inspectable. Buying from it fails.
- For nearest first, use `{"sort":"distance"}`. Ranking precedes pagination. Read `example_dish.distance_km` in search and `distance_km` on menus. These are approximate straight-line distances. Menu `eta_minutes` is the fastest matching estimate or null.
- `limits` can contain `diet`, `exclude_allergens`, `max_total` or `max_eta_minutes`. Discovery also accepts those fields inline. The tighter diet, union of excluded allergens and lower caps apply. Discovery checks one unit. Carry verbal restrictions into cart edits and preview as nested `limits` so they persist through checkout. A tool cannot enforce a preference that a caller never reports.
- `add_to_cart` defaults to adding one unit. `{"action":"set","dish_id":"D0001","quantity":1}` sets an existing line. `{"action":"replace","replace_dish_id":"D0001","dish_id":"D0005"}` swaps the old ID for the new ID, retaining quantity unless supplied. `{"action":"remove","dish_id":"D0005"}` removes the line. `{"action":"clear"}` alone empties the cart. Never clear just because a new choice is from a different restaurant.
- Quantity must be an integer from 1 to 99. An optional `request_id` UUID deduplicates the same non-clear edit for the same owner. Reusing the UUID with different data fails. Successful changes invalidate the preview. Each line includes name, quantity, unit price, subtotal, diet, Jain flag and allergens. Cart ETA uses the longest preparation time plus one trip. No charges are simulated beyond line subtotals.

### 5. Secure order confirmation

```mermaid
sequenceDiagram
    participant U as User
    participant C as Client
    participant T as Tools
    C->>T: preview_order
    T-->>C: Exact summary, expiry and preview ID
    C->>U: Show items, total, ETA, destination and expiry
    U->>C: Explicit yes
    C->>T: place_order with preview ID and yes
    T->>T: Lock, reprice and verify owner, policy and snapshot
    alt Total above INR 2000
        T-->>C: Challenge only, no order
        C->>U: Show amount and ask again
        U->>C: Separate yes
        C->>T: place_order with both IDs and yes
        T->>T: Revalidate, including original expiry
    end
    T->>T: Consume approval, insert order and clear cart atomically
    T-->>C: Placed receipt
```

The diagram shows the successful path. Stop on refusal, ambiguity, expiry or a change. A new preview supersedes the old one. The default lifetime is 300 seconds. The second call above ₹2,000 uses

```json
{"confirmation_id":"<same-preview-id>","additional_confirmation_id":"<challenge-id>","approval":"yes"}
```

Exactly ₹2,000 needs only the first approval. The challenge does not extend the deadline. The service stores digests, checks ownership and the exact snapshot, locks the relevant rows and uses a unique order-to-confirmation relationship. A duplicate cannot create another purchase. A caller's `yes` is an assertion. External software can send it without asking a human. Genie must bind each approval to a distinct authenticated reply and withhold the placement operation from autonomous model execution.

Tracking advances persisted events in order from PLACED to ACCEPTED, PREPARING, OUT_FOR_DELIVERY and DELIVERED. Default transition offsets are 30, 60, 120 and 180 seconds after placement. Cancel only while PLACED or ACCEPTED. Tracking catches up after a restart. No money or inventory moves.

## Results and failures

Read `isError` and `structuredContent`. The first `content` block holds equivalent JSON text for text-only clients. Both copies can contain private IDs. Keep them out of logs and model prompts. A successful challenge has `isError:false`. Only `state:"placed"` confirms placement.

```json
{"ok":false,"error":{"code":"ALLERGEN_CONFLICT","message":"Choose a dish without the excluded tags.","retryable":false,"details":{"allergens":["peanut"]}}}
```

Tool failures have `isError:true`. Inspect `error.code` before deciding what to ask. `INVALID_INPUT` means check arguments. `DIET_CONFLICT`, `ALLERGEN_CONFLICT`, `BUDGET_EXCEEDED` and `RESTAURANT_CLOSED` require a different choice. Unknown and foreign orders share `NOT_FOUND`. A stale, consumed or foreign ID can return `INVALID_CONFIRMATION`. Expiry or a changed snapshot requires a fresh preview. The [error table](API_CONTRACT.md#6-proposed-errors) covers remaining cases. HTTP authentication and protocol failures occur before business dispatch. An unknown tool raises JSON-RPC −32602. Do not automatically repeat an uncertain write even after a transient error.

## Safety annotations

All tools set `openWorldHint:false` because the simulator operates on a bounded internal catalogue. Hints help clients present decisions. Authorization and transaction checks remain mandatory.

| Tools | Read only | Destructive | Idempotent | Reason |
| --- | --- | --- | --- | --- |
| `search_restaurants`, `get_menu`, `view_cart` | Yes | No | Yes | No persistent changes |
| `add_to_cart` | No | Yes | No | Can increment, replace or clear. Retry IDs are optional |
| `preview_order` | No | Yes | No | Supersedes another approval and can tighten limits |
| `place_order` | No | Yes | No | Can issue a challenge or create an order and empty the cart. A replay is rejected |
| `track_order` | No | No | No | Appends due status events as time passes |
| `cancel_order` | No | Yes | Yes | Cancellation is terminal and repeating it after success has no further effect |
