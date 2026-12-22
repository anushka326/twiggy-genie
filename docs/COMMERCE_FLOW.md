# How a Twiggy order works

The [brief](../PROBLEM_STATEMENT.md) requires authenticated tools, filtered search, prep plus travel ETA, a simulator, code-enforced guardrails and an unexpired preview ID. The REST inputs, prices without extra fees, distance model, allowed cancellation window and approval exchange below are project decisions. Phase 3 implements commerce. The [API contract](API_CONTRACT.md) identifies the interfaces still planned.

## 1. Commerce workflow

```mermaid
flowchart TD
    User[Member or evaluator bearer] --> REST[FastAPI commerce routes]
    Future[Future authenticated MCP adapters] -.-> Services
    REST --> Services[Shared typed services]
    Services --> Search[Filter restaurants and menus]
    Search --> Edit[Choose dish IDs and quantities]
    Edit --> Cart[Validate and persist owned cart]
    Cart --> Quote[Recalculate and preview]
    Quote --> Wait[Show total and wait for user decision]
    Wait -->|edit| Edit
    Wait -->|yes| Verify[Recheck approval and current quote]
    Verify -->|over 2000 on first approval| Again[Show amount and ask again]
    Again -->|second yes with challenge| Verify
    Verify -->|all checks pass| Commit[Create order and empty cart atomically]
    Commit --> Read[Track history or cancel]
```

Use the verified subject to select records. Both member and evaluator bearers can order. Evaluators have a separate identity on each token request and cannot change their stored profile. No payment, refund or real dispatch happens.

### Discovery

The search service narrows the PostgreSQL join by profile city, optional cuisine, restaurant name, rating, open flag, text, spice and price floor. The general query matches restaurant or dish names. Menu text searches dish names. Matching is case-insensitive and SQL wildcard characters in user text are escaped. The joined results are bounded by the v1 city size of 500 dishes. The service applies the same diet, allergen, budget and ETA predicates to each candidate before grouping by restaurant. An eligible dish must pass every condition. A mixed menu can qualify.

Travel is computed once per candidate restaurant. Search returns the matching count, minimum unit price, fastest ETA and an example qualifying dish, using the cheapest dish and stable ID ordering. The fastest and cheapest dishes can differ. Use the selected dish's estimate to quote. Sort by restaurant rating descending by default or price or ETA ascending, with ID as the tie breaker. Page results with `offset` and `limit`. The default is ten and the maximum is twenty. Menu retrieval returns all qualifying rows including distinct IDs with the same name. There is no per-result database lookup.

### ETA worked example

Use Haversine distance between restaurant and profile coordinates with Earth radius 6,371 km. The evaluator's point is the mean of its city's restaurant coordinates, marked `approximate_location=true`. A member supplies coordinates. Missing or non-finite coordinates fail with `LOCATION_REQUIRED`.

```text
travel_minutes = ceil(distance_km × 60 / TRAVEL_SPEED_KMH)
dish_eta       = prep_minutes + travel_minutes
cart_eta       = max(line prep_minutes) + travel_minutes
```

The actual HTTP run returned **8.734 km** from R001 to the Bengaluru evaluator estimate. At the default 20 km/h, the trip rounds up to **27 minutes**. D0001 takes 10 minutes to prepare, giving **37 minutes**. Travel uses unrounded distance. Displayed km use three decimals. At zero distance only prep remains. The estimate assumes parallel cooking even for several quantities. It excludes real traffic and is independent of the accelerated simulation.

## 2. Guardrail decisions

```mermaid
flowchart TD
    Principal[Resolve authenticated owner] --> Scope[Read current profile and saved limits]
    Scope --> Candidate[Resolve official IDs and quantities]
    Candidate --> ScopeOK{One restaurant in city and open?}
    ScopeOK -->|no| Reject[Return structured error without purchase]
    ScopeOK -->|yes| Safe{Known tags and no allergen conflict?}
    Safe -->|no| Reject
    Safe -->|yes| Diet{Compatible diet and Jain flag?}
    Diet -->|no| Reject
    Diet -->|yes| Totals[Compute total and slowest prep plus travel]
    Totals --> Within{Within budget and ETA?}
    Within -->|no| Reject
    Within -->|yes| Allow[Allow mutation or return checked quote]
```

| Profile | Eligibility |
| --- | --- |
| veg | `veg_type=veg` |
| jain | `veg_type=veg` and `jain_friendly=true` |
| eggetarian | `veg_type` is veg or egg |
| nonveg | veg, egg or nonveg |

All four still exclude every forbidden allergen tag. The policy uses official tags only. Missing, unknown or malformed allergen metadata is ineligible. An empty list means the supplied dataset lists no tags. It cannot establish real-world allergy safety.

**Scope and totals.** Profile rules always apply. Explicit limits intersect allowed diets, union excluded tags and take the lower spending and ETA caps. Send request-specific constraints on the first cart edit. Search is read-only. Cart and preview limits persist until the cart empties. Only a separate authenticated member profile change can raise the saved budget. A request or approval cannot raise it. For a strict “under ₹300” pass `max_total=299`. “Up to” means inclusive. The future agent must translate these words.

**Price.** Every price is a current database integer in INR. Line subtotal is price times quantity. Total equals the sum of line subtotals with no taxes or fees added. An excess yields `BUDGET_EXCEEDED` with the total, budget and difference. In the live check three units at ₹343 cost ₹1,029. The ₹800 cap rejected the ₹229 excess and left the two-unit ₹686 cart unchanged.

**Availability.** `is_open` is authoritative. Closed listings can be inspected explicitly but cannot accept items, pass preview or be purchased. Overnight `open_hours` are preserved for display. No wall-clock override is applied to the official flag.

**Untrusted text.** Raw descriptions stay in the database. Catalogue queries defer this column and the output models omit it entirely. Eligibility, price, address, order status and approval depend on typed fields. Dish and restaurant names remain untrusted display strings. Phase 5 must escape them in the UI, keep tool data separate from system instructions, redact identifiers and authorize agent actions independently.

### Cart edits

One user has at most one current cart, with a single restaurant. `add` increments a line by one unless a quantity is given. `set` uses an exact positive quantity. `remove` deletes a line. For `replace` pass the new `dish_id` and old `replace_dish_id`. It preserves the old quantity by default and merges with a matching target. Each line must stay in 1–99. Clear explicitly before changing restaurants. If an edit fails the old cart persists.

An edit UUID is optional. Repeating the same request ID and payload returns the current cart without applying the mutation twice. Changing its payload yields `EDIT_CONFLICT`. Every successful edit increments the version and invalidates pending approvals. An existing cart can become ineligible after a profile change or closure. Viewing and removing lines is still possible. `blocked_by` identifies the reason. Checkout always revalidates all remaining items.

## 3. Confirmation state machine

```mermaid
stateDiagram-v2
    [*] --> Pending: preview issues ID
    Pending --> Consumed: yes at or below INR 2000
    Pending --> Challenge: first yes above INR 2000
    Challenge --> Consumed: second yes with both IDs
    Pending --> Invalidated: edit or new preview
    Challenge --> Invalidated: edit or new preview
    Pending --> Expired: deadline reached
    Challenge --> Expired: original deadline reached
    Expired --> [*]
    Invalidated --> [*]
    Consumed --> [*]
```

A preview returns the exact cart, restaurant, masked destination summary, estimated timing, approval requirement and expiry. It creates **no order**. A [secure random string](https://docs.python.org/3/library/secrets.html#secrets.token_urlsafe) represents 32 random bytes. The database stores only its digest plus the approved snapshot, owner, versions, total and expiry.

1. Show the preview. Wait for an explicit yes. REST requires `approval="yes"` and the original `confirmation_id`. The ID by itself fails validation.
2. If total is at most ₹2,000, successful verification creates one order. Above ₹2,000 the first call returns `state="additional_confirmation_required"` and `additional_confirmation_id`. It creates no order. A challenge cannot be supplied early.
3. Show the amount again. A new affirmative decision must accompany both IDs. The deadline stays at the original preview expiry, five minutes by default. Repeating just the first call never counts as the second decision.
4. Expiry is computed on access from the persisted deadline. A profile update, cart edit or replacement preview invalidates pending and challenged approvals. A price change, closure or changed restriction is checked again even if the cart version matches.

The explicit field records a client's assertion. It cannot prove a human said yes. Genie must keep the opaque IDs server-side, associate each prompt with a fresh authenticated user turn and require two distinct turns above the threshold. An edit or refusal clears the pending interaction. External assistants must present both prompts when required.

### Why a double click cannot make two orders

Writers acquire [PostgreSQL row locks](https://www.postgresql.org/docs/17/explicit-locking.html#LOCKING-ROWS) on the profile first, then the cart and lines. Placement locks the owner's confirmation and rereads dishes in ID order and the restaurant under shared locks. This serializes two checkouts for one owner while preventing a price or availability change during the write. The server checks the database clock after lock waits. No database transaction spans a user's decision.

Only the final successful transaction inserts the order, frozen line items and initial event, marks the approval consumed and empties the cart. A unique confirmation foreign key on orders also prevents duplicate creation. Losing a response requires reconciling history. Replays return a conflict. Order lines are insert-only through this service and future catalogue edits cannot rewrite the receipt.

## 4. Order lifecycle

```mermaid
stateDiagram-v2
    [*] --> PLACED
    PLACED --> ACCEPTED: 30 seconds
    ACCEPTED --> PREPARING: 60 seconds since placement
    PREPARING --> OUT_FOR_DELIVERY: 120 seconds since placement
    OUT_FOR_DELIVERY --> DELIVERED: 180 seconds since placement
    PLACED --> CANCELLED
    ACCEPTED --> CANCELLED
    CANCELLED --> [*]
    DELIVERED --> [*]
```

These accelerated demo offsets are configurable. Tracking, history and cancellation lock the owned order, compare the persisted placement timestamp with current time and append every due transition once. A restart causes no lost progress. The event time records when the transition was due. Stored state catches up on access. There is no periodic worker or streaming push in this phase.

Cancel only while PLACED or ACCEPTED. At the PREPARING cutoff or later the service saves any due events and returns `CANNOT_CANCEL`. Repeating an already successful cancellation returns the same terminal state and timeline. A missing and a foreign order both return 404. A future event stream can consume the persisted history.

## 5. Database relationships

```mermaid
erDiagram
    USERS ||--|| PROFILES : owns
    USERS ||--o| CARTS : owns
    USERS ||--o{ CART_REQUESTS : deduplicates
    RESTAURANTS ||--o{ DISHES : lists
    RESTAURANTS o|--o{ CARTS : supplies
    CARTS ||--o{ CART_ITEMS : contains
    DISHES ||--o{ CART_ITEMS : identifies
    CARTS ||--o{ CONFIRMATIONS : previews
    USERS ||--o{ CONFIRMATIONS : authorizes
    CONFIRMATIONS ||--o| ORDERS : permits
    USERS ||--o{ ORDERS : owns
    RESTAURANTS ||--o{ ORDERS : fulfills
    ORDERS ||--|{ ORDER_ITEMS : freezes
    DISHES ||--o{ ORDER_ITEMS : identifies
    ORDERS ||--|{ ORDER_EVENTS : records
```

Revision `0002_commerce` adds seven tables. Composite keys enforce that cart lines belong to their menu, confirmations to their owner's cart and orders to the same owner's confirmation. A partial unique index permits at most one active approval per cart. The order event key prevents recording the same status twice. Checks constrain quantities, positive prices, totals, versions and legal states.
