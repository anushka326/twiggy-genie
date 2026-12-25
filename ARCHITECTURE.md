# Twiggy Genie architecture

Commerce, authenticated MCP and the Genie agent run locally. The [Phase 5B web app](docs/FRONTEND_ARCHITECTURE.md) runs on its own origin. See the [brief](PROBLEM_STATEMENT.md), [Genie architecture and seven diagrams](docs/AGENT_ARCHITECTURE.md), [MCP walkthrough](docs/MCP_TOOLS.md), [commerce flow](docs/COMMERCE_FLOW.md) and [Phase 5A evidence](docs/PHASE_5A_REPORT.md).

## One purchase path

```mermaid
flowchart LR
    UI[Genie web app] -->|chat and SSE| Agent[Genie agent]
    UI -->|auth and profile| REST[FastAPI Commerce API]
    Agent <-->|native tool proposals| LLM[Groq]
    Agent <-->|conversation and turn records| DB
    Agent -->|SDK client over HTTP| MCP[Authenticated /mcp]
    External[External MCP client] -->|Streamable HTTP| MCP
    MCP --> Commerce[Commerce services and policies]
    REST --> Commerce
    Commerce --> DB[(PostgreSQL)]
    Simulator[Status simulator] --> Commerce
```

FastAPI routes REST as before. An exact ASGI route forwards `/mcp` to the [official Python SDK](https://github.com/modelcontextprotocol/python-sdk). The parent lifespan enters the SDK session manager before serving requests and exits it before disposing the database engine. Stateless JSON responses avoid server affinity and session reattachment. Each request authenticates, then the SDK handles the protocol and dispatches to Commerce in a worker thread. REST and MCP both use the same transaction code.

The web client uses React, Vite, TypeScript and Tailwind with accessible forms and dialogs. The chat coordinator runs alongside REST and MCP.

Genie uses [the asynchronous client](backend/app/mcp/client.py). Supply a trusted server base URL and credentials for the verified chat user on the server. Discover tools via `tools/list` and adapt the live schemas to the chosen provider. Keep private identifiers in server state. The coordinator allows placement only after distinct authenticated approval events. Use one client per identity with response caching off. Never put a bearer in the model context or use model-supplied destinations.

## Data model

PostgreSQL is hosted on Supabase for development. Alembic revision `0001_foundation` owns the first four tables below in the private `twiggy` schema. Revision `0002_commerce` adds the next seven tables, through `order_events`. Revision `0003_chat` adds two tables. Revision `0004_food_memory` brings the total to 14 application tables. SQLAlchemy 2 uses synchronous Psycopg 3 sessions scoped to each request. FastAPI runs the synchronous handlers in its worker pool, keeping the transaction boundaries straightforward. MCP runs authentication and tool execution in separate short-lived SQLAlchemy sessions via AnyIO workers. Neither session spans the time the user spends considering a preview. Pydantic 2 validates API inputs and outputs. Account times use timezone-aware `timestamptz` with UTC timestamps, prices and budgets are integer INR, and new application identities are UUIDs. Preserve source IDs and restrict deletion of referenced catalogue records.

Member signup inserts a user and profile in one transaction. Only the verified JWT subject selects the profile. Member writes lock the profile and increase its version so later previews can reject stale information. The evaluator route always inserts a fresh expiring account using the supplied profile and mean coordinates of all 20 restaurants in its city. Its bearer has MCP purpose. Identity reads and commerce accept this bearer. Only members can edit their profiles. See [account endpoints](docs/API_CONTRACT.md).

| Table | Columns and constraints | Indexes and relationships |
| --- | --- | --- |
| `restaurants` | `id text PK` matching R plus 3 digits, `name, city, cuisine, description, open_hours text`, `lat, lng numeric(8,5)` in ±90/±180, `rating numeric(2,1)` 0–5, `is_open boolean`, `price_band smallint` 1–4 | Index `(city,is_open,cuisine,rating DESC)`. Retain untrusted description for fidelity |
| `dishes` | `id text PK` matching D plus 4 digits, `restaurant_id FK`, `name text`, `veg_type` in veg/egg/nonveg, `jain_friendly boolean` implies veg, `spice_level smallint` 0–5, `allergens text[]` with known tags, `price, prep_minutes int` positive, `rating numeric(2,1)` 0–5 | Many to one restaurant. Index `(restaurant_id,veg_type,price)`. Unique `(restaurant_id,id)` supports composite line FK. Names repeat |
| `users` | `id PK`, `kind` member/eval, normalized `email` and `password_hash` required for members and null for eval, `created_at`, optional `expires_at` for eval | Unique non-null email, index expiry for cleanup. Each eval request inserts a distinct row |
| `profiles` | `user_id PK/FK users`, `address` optional for city-only eval, `city, lat, lng, approximate_location, diet, allergens, budget, version`. Enforce city, coordinate bounds, four profile diets, tag vocabulary, positive budget and version | One per user, same transaction as signup. Revision increases on every relevant edit |
| `carts` | `id PK`, `user_id FK UNIQUE`, nullable `restaurant_id FK` for empty cart, `version`, `limits jsonb` validated by policy, `updated_at` | One current cart per user. Unique `(id,user_id)` and `(id,restaurant_id)` for ownership and menu integrity |
| `cart_items` | `cart_id, restaurant_id, dish_id, quantity`, PK `(cart_id,dish_id)`, quantity 1–99 | Composite FKs to cart and dish by their restaurant. No user-supplied prices |
| `cart_requests` | `user_id FK, request_id, payload_digest, resulting_version, created_at`, PK `(user_id,request_id)` | Only for edits with a request UUID. A repeat can read the current cart without applying the edit again |
| `confirmations` | `id PK, user_id, cart_id, cart_version, profile_version, snapshot jsonb, total, token_digest UNIQUE, stage, expires_at`, optional `challenge_digest, consumed_at` | Composite FK `(cart_id,user_id)`. Unique `(id,user_id)` and at most one active row per cart via partial unique index. Index expiry |
| `orders` | `id PK, user_id FK, confirmation_id UNIQUE, restaurant_id FK, address_snapshot, total, eta_minutes, status, placed_at, updated_at`. Store frozen positive total and allowed status | Composite FK `(confirmation_id,user_id)` prevents cross-owner checkout. Index `(user_id,placed_at DESC)` and active status/time for simulation |
| `order_items` | `order_id FK, dish_id FK, name, unit_price, quantity, veg_type, jain_friendly, allergens`. PK `(order_id,dish_id)`. Positive price and quantity | Many per order. Snapshot fields preserve history if the menu changes |
| `order_events` | `order_id FK, status, occurred_at`. PK `(order_id,status)` | Append once per transition. Index `(order_id,occurred_at)` for the timeline |
| `conversations` | UUID, owner FK, title, sequence, JSON state, encrypted pending proof, active run and deadline, timestamps | Lock at claim and finish. Read by authenticated owner |
| `agent_runs` | UUID, conversation FK, sequence, event UUID, reply prompt UUID, message, JSON response and timestamp | Unique event and sequence within the conversation. One row per user and assistant exchange |
| `food_memory` | One user PK and FK, enabled, cuisine, spice, learn_after, updated_at | Explicit preferences and cutoff. Inferred counts come from owned non-cancelled receipt lines |

Use database checks for scalar ranges and allowed values. Use the service transaction for cross-row rules such as totals and state transitions. Validate array entries against the reviewed tag set. With just 25 dishes per menu, start with indexed joins and an array overlap check. Add more indexes only after measuring real queries. No vector store or cache service is needed.

**Seed boundary.** Run the [inspector](scripts/inspect_dataset.py) first. Import restaurants then dishes from JSON inside a transaction. Validate all IDs and relationships, compare existing rows on a second run and stop on unexpected drift. No truncation, renumbering or silent normalization. Keep the two pairs of duplicate-looking records and 430 zero-spice rows. Keep `intents.json` and its `expect` labels exclusively in the evaluation harness.

## Deterministic shopping rules

1. **Location.** Require members to enter an address and coordinates via profile inputs or a location pin. For the official city-only token request, use the arithmetic mean of that city's restaurant coordinates as a reproducible estimate. Set `approximate_location=true`, show the city and document the approximation. Never request an extra address from the evaluator. No paid geocoder is required.
2. **ETA.** Calculate Haversine distance in km with Earth radius 6,371 km. Proposed travel minutes are `ceil(distance_km × 60 / 20)` at an assumed 20 km/h. Add each dish's `prep_minutes`. For one restaurant assume parallel cooking, so cart ETA uses maximum prep plus one trip. At 4 km and 15 minutes prep the estimate is 27 minutes. Test zero distance, boundary rounding, and a changed destination.
3. **Availability.** Treat `is_open` as the dataset's authoritative snapshot, independent of the evaluator's wall clock. Show `open_hours` as schedule metadata. Twelve schedules cross midnight. If live hours are later required, use Asia/Kolkata and handle overnight intervals separately. A false flag always blocks adding, previewing and placing.
4. **Selection.** Match by city and apply cuisine/rating to the restaurant. Require one dish to satisfy all dish constraints at once. Remove excluded tags and incompatible diets first. Rank the remaining options deterministically. Search and menu are advisory. A direct dish ID goes through the same checks.
5. **Cart.** Choose one restaurant per cart for a single ETA and closure check. Explicitly resolve restaurant changes before changing items. Compute `sum(unit_price × quantity)` from current rows. No unspecified taxes or fees. Enforce the lower of profile and request caps for the complete total. Genie maps “under ₹300” to the inclusive cap ₹300 following the Phase 5A example. The earlier analysis considered a strict inequality. The evaluation follows the explicit inclusive `max_total` fields. The [security design](docs/SECURITY_DESIGN.md) covers stale previews, concurrency and safety.

### Lifecycle and cancellation

The implemented clock-driven simulator uses PLACED at 0 seconds, ACCEPTED at 30, PREPARING at 60, OUT_FOR_DELIVERY at 120 and DELIVERED at 180 by default. Configure four increasing offsets via `SIMULATOR_SECONDS`. These accelerated demo times are separate from delivery estimates. Tracking, history and cancellation lock the order and persist every due event from the stored placement time. Lazy catch-up survives restarts without a background worker. Cancellation in PLACED or ACCEPTED records CANCELLED and prevents further progression. Tests inject a clock.

## How Genie decides what to do

The current adapter uses Groq native function calling. A monotonic per-process cooldown protects the shared key and exposes only wait state and seconds to authenticated clients. [Failure handling](docs/PROVIDER_RELIABILITY.md) distinguishes a bounded read retry from actual MCP mutations.

1. Load the owned conversation and profile. Ask `view_cart` for the current contents when resolving a line. Parse common amounts, exclusions, quantities and time limits outside the model. Save those limits with the chat and tighten them at the shopping boundary.
2. A pending approval takes priority. Only a new explicit user yes for the shown snapshot advances it. A no cancels the pending action. An edit discards it and requires a new preview. Use a server-side coordinator for this branch, never a model-generated yes.
3. With no clear dish or referent, ask **one** targeted question and stop. “Make it two” with an empty cart needs an item. With one referenced line, send an absolute `set` to two. For a milder swap, find a compatible item with lower spice and replace atomically after resolving any ambiguity.
4. Expose allowed typed tools to the model. Validate arguments, inject stricter stored limits, enforce allowed actions and call the authenticated MCP endpoint. Redact results, stream a readable summary and update the cart from returned data. The model cannot dispatch `place_order`. Only the coordinator may do so via MCP.
5. Stop on clarification, refusal, preview, user approval needed, completion or failure. Defaults are six model rounds, ten attempted tool calls and 90 seconds of agent execution per turn. Reject loops and duplicate writes. Stream safe response text, never premature success. A preview pauses the loop across turns.

## Account memory and language

The [SQL ranking](docs/PREFERENCE_MEMORY.md) orders distinct dishes by frequency, taste matches, recency and ID. The account snapshot is separate from chat context. Clearing moves a learning cutoff. Remembered items pass through the same MCP checks and consent states as fresh choices. The backend recognizes a limited set of [mixed-language commands](docs/MULTILINGUAL_SUPPORT.md) and preserves current profile restrictions. It treats unsupported mutations as ambiguous.

The browser uses India time to choose a question. It never orders on a timer. [Speech input](docs/VOICE_ORDERING.md) edits the same draft and requires explicit submission. Output reads sanitized assistant text on request. Neither voice nor memory changes public MCP schemas.

## Web app

See [the frontend architecture](docs/FRONTEND_ARCHITECTURE.md) for the API client, route boundaries, session model, event parser, shared cart and checkout. [Browser verification](docs/BROWSER_TEST_REPORT.md) records what ran.

| View | Components and key behavior |
| --- | --- |
| Signup, login and profile | Credentials form, city/address and location inputs, four diet choices, allergen selector, INR budget and clear validation |
| Genie chat | Streaming messages, conversation history, expandable redacted tool calls, one-question replies and safe alternatives |
| Cart and review | Side panel on desktop and accessible drawer on mobile. Show quantity, price, restrictions, total, ETA, expiry and destination. Genie edits via MCP. Explicit menu and quantity controls call the shared Commerce REST API. Separate the two approval prompts |
| Orders | Own history, status timeline, cancellation eligibility and refresh. Bounded authenticated SSE is available for orders placed in the chat |

Use an authenticated fetch stream for chat, graceful disconnect handling and a final authoritative cart refresh. Never render arbitrary HTML. Deploy only with approval to Vercel for the web app and one Railway or Render backend with HTTPS and persistent PostgreSQL. Verify streaming, exact path routing and bearer forwarding on the deployed host.

## Evaluation and walkthrough

The [evaluation architecture](docs/EVALUATION_ARCHITECTURE.md) connects fresh authenticated chat runs to a separate catalogue validator and owner-scoped state checks. It also shows the independent SDK and rollback-only test paths. Read [the walkthrough](docs/EVALUATION_WALKTHROUGH.md) alongside [measured results](docs/PHASE_6A_REPORT.md).

Groq receives a compact projection of the discovered schemas. Omission represents optional filters. The dispatcher validates against the original input and output schemas. A turn can reuse an identical successful catalogue lookup before any edit. Cart state and approval decisions always use authoritative reads. Cuisine categories and generic meal words are kept separate from dish-name filters. Safe metrics expose the names of corrected fields and timings without free-text arguments or checkout handles.

Receipt, event and preview instants require time zones and serialize in UTC. This keeps a server-generated timestamp and its reloaded PostgreSQL value identical across session offsets. Availability continues to use the official snapshot.
