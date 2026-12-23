# Genie from request to receipt

An agent can choose an operation, run it, inspect what happened and decide what to do next. A text reply alone cannot tell us whether a cart changed. For “make it one instead”, Genie reads the owned cart, resolves one line, sends an absolute quantity edit and displays the returned total. If the edit never ran, it cannot show a successful edit.

## 1. Complete architecture

```mermaid
flowchart TD
    User[Authenticated chat client] -->|JSON or fetch SSE| API[FastAPI chat routes]
    API -->|verify identity and reserve turn| Store[Chat store]
    Store <-->|owner and run records| DB[(PostgreSQL)]
    API --> Agent[Genie coordinator]
    Agent --> Policy[Intent, limits and consent]
    Policy -->|permitted planning| Groq[Groq tool calling]
    Groq -->|proposed functions| Validate[Allowlist and schema checks]
    Policy -->|server controlled actions| Validate
    Validate --> Client[Official Python MCP client]
    Client -->|bearer over HTTP| MCP[Exact /mcp endpoint]
    MCP --> Commerce[Commerce services and guardrails]
    Commerce <--> DB
    MCP -->|structured result| Agent
    Agent -->|selected data for another decision| Groq
    Agent -->|verified cards and events| API
    Agent -->|save answer and private prompt| Store
```

The same process runs both endpoints, with a real HTTP boundary between them. The agent uses [the existing SDK client](../backend/app/mcp/client.py). Authentication, profile reads and conversation storage use short database sessions. All shopping reads and writes use MCP. The coordinator owns consent. Commerce owns prices, quantities, policy enforcement, receipt creation and transitions.

| Module under [agent](../backend/app/agent/) | Job |
| --- | --- |
| `provider.py` | Stream native functions, text and measured usage through a small provider interface |
| `prompt.py` | Separate system instructions from the current request, prior turns and selected data |
| `tools.py` | Discover, translate, validate and execute MCP calls, redact traces and measure latency |
| `policy.py` | Extract common restrictions, resolve references, screen text and classify consent |
| `engine.py` | Route one turn, enforce call limits, stream verified cards and record outcomes |
| `checkout.py` | Preview, ask, consume a fresh reply, track and cancel through MCP |
| `store.py` | Verify ownership, reserve one event, load context and finish the run |

## 2. Model and MCP execution loop

```mermaid
flowchart TD
    A[Claim event and load profile] --> B[Initialize MCP and list tools]
    B --> C{Intent and trusted state}
    C -->|approval, checkout, status or cart read| D[Coordinator chooses one safe step]
    C -->|missing reference| Q[Ask one question]
    C -->|search or resolved edit| E[Offer permitted live schemas to Groq]
    E --> F{Native calls returned?}
    F -->|no| G[Use verified rows or clarify]
    F -->|yes| H[Validate whole batch and restrict arguments]
    D --> H
    H --> I[Call MCP serially and validate result]
    I -->|read results| J[Append assistant call and matching tool result]
    J -->|within limits| E
    I -->|edit or coordinator result| K[Render server facts]
    I -->|refusal or error| L[Explain safe next step]
    G --> M[Save outcome]
    K --> M
    Q --> M
    L --> M
```

1. Open an authenticated client at the configured URL. Initialize and require one complete discovery page with exactly the eight official names. Fail closed on a changed inventory. The [published schemas](mcp-tools.json) are a review artifact. Runtime uses live discovery.
2. Native function calling means Groq returns a named function with JSON arguments and a call ID. For discovery the model sees `search_restaurants` and `get_menu`. A resolved, user-requested edit exposes only `add_to_cart` with required tool choice. Cart reads, clear, targeted swaps, checkout, tracking and cancellation have deterministic routes. No provider call is needed for an explicit yes.
3. Translate local schema references into inline fields, drop titles, keep descriptions and field constraints. The form of `add_to_cart` shown to Groq merges edit and clear properties. Its conditional root union remains authoritative at dispatch. The model cannot invent an operation or bypass the full schema. Review [prompt decisions](AGENT_PROMPTS.md).
4. Parse finite JSON arguments, check names, action, IDs, quantity and the original discovery schema. Add server restrictions and validate again. A new restaurant or dish reference needs a user-supplied ID or trusted context. A model suggestion alone cannot authorize a write. Resolve edits against the current cart, prior displayed choices or an explicit catalogue ID.
5. Execute proposed reads in order. A batch may contain independent reads. A mutation must be alone. Serial execution preserves provider result order and avoids dependency and checkout races. Validate structured responses against the live output schema. On reads, append the assistant function calls and a tool message per call ID with compact verified rows.
6. Continue planning within bounds. As Groq selects known IDs, stream matching cards and text from those rows. Use available verified rows when a selection is missing. Do not echo generated claims. Stop on direct results, refusal, clarification, preview, approval, failure or limits. Save before final completion.

## 3. Multi-turn memory

```mermaid
sequenceDiagram
    participant U as User
    participant G as Genie
    participant S as Conversation store
    participant M as MCP
    U->>G: Find eligible choices
    G->>M: search_restaurants with limits
    M-->>G: Verified dish IDs and prices
    G->>S: Persist displayed order and constraints
    G-->>U: Numbered cards
    U->>G: Add two of the second option
    G->>S: Resolve previous option index 1
    G->>M: add_to_cart with ID and quantity 2
    M-->>G: Current cart
    G-->>U: Verified amount
    U->>G: Make it one instead
    G->>M: view_cart
    G->>M: add_to_cart with action set and quantity 1
    M-->>G: Revised cart
    G-->>U: Revised amount
```

Revision `0003_chat` follows `0002_commerce`. Each owned conversation has a sequence, structured state, encrypted pending proof and a short reservation. One `agent_runs` row stores the user text, event UUID, optional reply reference and eventual response including traces and metrics. Conversation sequence orders turns. Event sequence orders frames within one run. The unique event key prevents re-execution. A duplicate with changed input conflicts.

Load up to six completed turn pairs by default, trimming user and assistant text to 400 and 450 characters per entry. Structured state holds at most three displayed options, focus, restaurant, current goal, active limits, prompt metadata and up to ten order references. Historical cards describe earlier results. Always re-read the live cart when resolving an edit. A restart can resume a saved prompt with the same key. An abandoned running turn enters reconciliation after its lease expires.

**Limits.** The saved profile stays active. User-declared recognized exclusions are added, diet becomes stricter and budget and ETA use the tighter caps. “Under ₹400” maps to an inclusive cap of ₹400 per the Phase 5A example. A group size can reduce the per-unit search ceiling. For common spice wording, spicy starts at 3/5, mild ends at 1/5 and “less spicy” reduces the focused level, defaulting to a maximum of 2 without a known level. A swap checks the original menu item and prefers a lower-priced eligible result. The optional `limits.min_spice` and `limits.max_spice` carry these checks into Commerce. Existing cart constraints persist until emptied. Explicit preference changes may therefore require starting over with an empty cart.

**Memory scope.** Permanent restrictions come from the current profile. Change them through member profile routes. Conversation restrictions persist within that conversation. A request for “my usual” uses the first dish ID in the last simulated receipt in this chat, even if the order was later cancelled. Recheck the dish via MCP and disclose the suggestion source. No automatic add, inferred allergy, saved favorites or cross-chat ranking. This is partial G2.

## 4. Consent states

```mermaid
stateDiagram-v2
    [*] --> SHOPPING
    SHOPPING --> PREVIEW_READY: preview_order succeeded
    PREVIEW_READY --> AWAITING_APPROVAL: emit quote and prompt
    AWAITING_APPROVAL --> ORDER_PLACED: matching yes and total at most 2000
    AWAITING_APPROVAL --> AWAITING_ADDITIONAL_APPROVAL: matching yes above 2000
    AWAITING_ADDITIONAL_APPROVAL --> ORDER_PLACED: matching second yes
    AWAITING_APPROVAL --> PREVIEW_INVALIDATED: edit, rejection, expiry or mismatch
    AWAITING_ADDITIONAL_APPROVAL --> PREVIEW_INVALIDATED: edit, rejection, expiry or mismatch
    PREVIEW_INVALIDATED --> PREVIEW_READY: fresh preview
    PREVIEW_INVALIDATED --> SHOPPING: edit
    ORDER_PLACED --> SHOPPING: new cart
```

`PREVIEW_READY` is transient. `RUNNING` marks a reserved turn during a request. The public prompt includes a random UUID, source event, expiry, stage and total. The proof remains encrypted separately. A new authenticated event must contain both the current public prompt reference and an unambiguous affirmative message. Even “yes” alone needs that reference in the HTTP body. The UI can attach it for a typed reply to the displayed question. An unrelated turn retires the prompt. Replays return the old answer without another placement. Commerce verifies versions, availability, ownership, expiry and total under lock at placement.

## 5. Above ₹2,000

```mermaid
sequenceDiagram
    participant U as Authenticated user
    participant G as Genie
    participant M as Commerce via MCP
    U->>G: Checkout, event A
    G->>M: preview_order
    M-->>G: Quote and private confirmation
    G-->>U: Items, INR 2100 and prompt P
    U->>G: Yes, event B replying to P
    G->>M: place_order with confirmation
    M-->>G: Additional challenge, no order
    G-->>U: High amount warning and fresh prompt Q
    U->>G: Yes, event C replying to Q
    G->>M: place_order with both proofs
    M-->>G: One committed receipt
    G-->>U: Simulated order placed
```

At exactly ₹2,000 event B can place the order. A high-value challenge retains the original five-minute expiry. Each prompt is reserved once by a row lock before network I/O. No loop can supply both approvals. See [the trust boundary](SECURITY_DESIGN.md) for external clients.

## 6. Streaming

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Chat task
    participant L as Groq
    participant M as MCP
    participant S as Store
    C->>G: POST stream with event UUID
    G-->>C: message_started
    G->>L: Allowed functions and request
    L-->>G: Streamed function fragments
    G-->>C: tool_started
    G->>M: Validated call
    M-->>G: Structured response
    G-->>C: tool_completed
    G->>L: Compact tool results
    L-->>G: Selected IDs
    G-->>C: recommendation and assistant_delta
    G-->>C: metrics
    G->>S: Save answer and events
    G-->>C: done
```

Provider deltas are consumed incrementally. Function arguments must finish before execution. Recommendation text streams in verified card-sized pieces. Direct cart, receipt, clarification and failure messages can be a single delta. This avoids presenting unchecked model prose or a partial purchase claim. A dropped client leaves one bounded task to finish. Reconnect by loading history or replaying the same event. A separate status subscription reads `track_order` every ten seconds, emits changes and stops at a terminal status, disconnect, error or configured deadline.

## 7. Failure and retry

```mermaid
flowchart TD
    Problem[Failure] --> Type{Where?}
    Type -->|bad input or policy| Deny[Explain refusal without retry]
    Type -->|provider before output| Retry{Transient and delay within limit?}
    Type -->|catalogue or cart read| Retry
    Retry -->|yes| Once[One backoff with jitter then retry]
    Retry -->|no| Return[Report safe error]
    Type -->|write outcome unknown| Block[Mark uncertain and stop]
    Type -->|save failed| Inspect[Check history, cart and orders]
    Block --> Inspect
    Inspect --> New[Fresh explicit action only after review]
```

Defaults are six model iterations, ten tool attempts, 90 seconds of execution, 35 seconds per tool and a 30-second HTTPX provider timeout. The overall execution budget includes discovery and retries. Database reservation and final persistence are outside that timer. For retryable provider errors before usable output, or transient search, menu and cart reads, allow one retry using a 200 ms exponential base with up to 100 ms jitter. Honor numeric Retry-After up to five seconds. Longer waits return control to the client. Do not retry deterministic denials or ambiguous writes.

The cart edit request UUID is derived from the run. On a possible lost write, require a cart check and review of order history. The official tools do not list orders. If a placement response is lost, do not infer a receipt from an empty cart. Use authenticated order history for reconciliation. For event formats, observability and recovery see [the chat API](CHAT_API.md).
