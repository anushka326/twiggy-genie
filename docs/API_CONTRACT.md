# Commerce and MCP contracts

**Phase 5B status.** Section 1 contains the organizer requirements. Sections 2–6 describe our implemented design choices for MCP, subject to future guidance. Section 7 covers REST. The [complete JSON Schemas](mcp-tools.json) and [tool reference](MCP_TOOLS.md) specify the wire format. [Genie chat](CHAT_API.md) is a separate application interface. All chat paths, event shapes and prompt UUIDs are local design choices.

## 1. Official requirements

Authority comes from the [required contract and M1–M6](../PROBLEM_STATEMENT.md) and the supplied `data/raw/README.md`. The only specified HTTP API for evaluator setup is **POST /api/eval/token**. Send a JSON profile, for example

```json
{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}
```

The allowed `diet` strings are exactly `veg`, `jain`, `eggetarian` and `nonveg`. The profile has an allergen array, city string and budget. The number 500 is the example in the brief. Every request must create a **fresh user** with that profile, even for identical inputs. Return the following JSON shape with the actual token in the string.

```json
{"token":"..."}
```

Use that token as `Authorization: Bearer <token>` on the remote **Streamable HTTP** MCP endpoint **/mcp**. Each user has their own bearer. Genie and external clients use the same eight tools with typed input and output schemas.

| Exact required name | Official purpose or condition |
| --- | --- |
| `search_restaurants` | Restaurant search. M2 requires cuisine, veg, price, rating and ETA filters |
| `get_menu` | Restaurant menu. Dataset README uses R001 as an example |
| `add_to_cart` | Cart change. Dataset README uses D0001 as an example |
| `view_cart` | User's current cart |
| `preview_order` | Returns a confirmation ID |
| `place_order` | Requires a valid, unexpired confirmation ID from `preview_order` |
| `track_order` | Order status |
| `cancel_order` | Cancellation |

ETA includes prep plus distance-based travel to the user's address. Preserve catalogue IDs. Closed restaurants cannot take orders. Genie must show the preview and wait for an explicit yes. Orders **above ₹2,000** require another confirmation. The brief specifies neither a second tool nor the representation of that step.

There are no official argument spellings, output property names for the tools, HTTP success codes, error formats, expiry lengths, cancellation window, travel speed, address fallback or required SDK version in the supplied materials. None of the following design choices changes the contract above.

## 2. Proposed transport and validation

- Serve `/mcp` directly with the [official Python SDK](https://github.com/modelcontextprotocol/python-sdk) 2.4.0 over [Streamable HTTP](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http). The server is stateless and returns JSON for requests. Clients should offer both `application/json` and `text/event-stream`. Use POST. Authenticated GET and DELETE have no stream or retained session to manage and return 405. The [setup guide](MCP_CLIENT_SETUP.md) covers both tested protocol versions.
- The token route accepts JSON directly, without signup, address, API key or prior login. Return HTTP 200 and only `token` on success. Validate exact diet, supported city, known allergen strings and positive integer INR budget. Reject malformed data with 422. Deduplicate recognized allergens. Never drop an unknown restriction silently. For city-only evaluator profiles use a clearly labelled approximate destination as described in [architecture](../ARCHITECTURE.md). The evaluation harness supplies missing sample budgets itself.
- Authenticate each MCP request before dispatch. Only the verified subject supplies identity. No `user_id`, client-computed prices or profile overrides in tool inputs. Emit JSON Schema from shared Pydantic models and validate both directions. Publish `inputSchema` and `outputSchema` via `tools/list`. Follow the [MCP tools specification](https://modelcontextprotocol.io/specification/latest/server/tools) for `tools/call` and `structuredContent`. Include a matching JSON text rendering for clients that consume text. Remove sensitive values from logs and agent context before forwarding anything.
- Each input is an object, even `{}`. Unlisted parameters are rejected to catch typos and unsafe overrides. Only plain JSON types cross the wire. Keep changes to wire names in the adapter and contract tests so later organizer guidance can replace proposals without changing business rules.

## 3. Proposed types

The following shorthand highlights the common fields. The [schema export](mcp-tools.json) includes every property, required list, default, null variant, pattern, bound and result branch. `?` means optional. Money is whole INR, durations are minutes, timestamps are UTC RFC 3339 and IDs are strings. Inputs must be JSON objects. Omit unused fields. Pydantic also enforces cross-field conditions in section 4.

```text
RestaurantId = string matching ^R[0-9]{3}$
DishId       = string matching ^D[0-9]{4}$
OrderId      = UUID string
Secret       = nonempty opaque string
City         = Bengaluru | Mumbai | Delhi | Hyderabad | Chennai | Pune
Diet         = veg | jain | eggetarian | nonveg
Tag          = dairy | egg | gluten | peanut | shellfish | soy | tree_nut
Cuisine      = Biryani | Chinese | Desserts | Healthy | North Indian |
               Seafood | South Indian | Street Food
Status       = PLACED | ACCEPTED | PREPARING | OUT_FOR_DELIVERY | DELIVERED | CANCELLED
Sort         = rating | price | eta | distance
EditAction   = add | set | remove | replace
Limits       = {max_total?:int>=0, exclude_allergens?:Tag[], diet?:Diet,
                max_eta_minutes?:int>=0, min_spice?:int[0..5], max_spice?:int[0..5]}
Filters      = {query?:string, dish_name?:string, dish_id?:DishId, veg_only?:boolean,
                min_price?:int>=0, max_price?:int>=0, ...Limits,
                min_spice?:int[0..5], max_spice?:int[0..5], limits?:Limits}
Restaurant   = {id:RestaurantId, name:string, city:City, cuisine:Cuisine,
                rating:number[0..5], price_band:int[1..4], open_hours:string,
                is_open:boolean, lat:number, lng:number}
Dish         = {id:DishId, restaurant_id:RestaurantId, name:string,
                veg_type:veg|egg|nonveg, jain_friendly:boolean, spice_level:int[0..5],
                allergens:Tag[], price:int>0, prep_minutes:int>0, rating:number[0..5],
                distance_km:number, travel_minutes:int>=0, eta_minutes:int>=0, estimated:true}
Match        = {restaurant:Restaurant, min_price:int>0, eta_minutes:int>=0,
                matching_dishes:int>0, example_dish:Dish}
Line         = {dish_id:DishId, name:string, quantity:int>0, unit_price:int>0,
                subtotal:int>0, veg_type:veg|egg|nonveg, jain_friendly:boolean,
                allergens:Tag[]}
Cart         = {version:int>=0, restaurant_id:RestaurantId|null, items:Line[],
                subtotal:int>=0, total:int>=0, eta_minutes:int|null, limits:Limits, city:City,
                estimate:Estimate|null, approximate_location:boolean, blocked_by:string|null}
Estimate     = {distance_km:number, travel_minutes:int, prep_minutes:int, eta_minutes:int, estimated:true}
Preview      = {cart:Cart, restaurant:Restaurant, guardrails_passed:true,
                destination_summary:string, confirmation_id:Secret,
                expires_at:timestamp, requires_additional_confirmation:boolean}
Order        = {order_id:OrderId, restaurant_id:RestaurantId, items:Line[],
                total:int>0, status:Status, placed_at:timestamp, updated_at:timestamp,
                eta_minutes:int>=0, can_cancel:boolean, events:[{status:Status, occurred_at:timestamp}]}
Challenge    = {state:"additional_confirmation_required", total:int>2000,
                additional_confirmation_id:Secret, expires_at:timestamp, message:string}
```

Catalogue enums reflect v1. Generate them from a reviewed vocabulary and test against the seed. `CANCELLED` is the proposed terminal branch. The five forward status names come from M2. Omit raw descriptions and personal address details from model-facing objects. Show a masked destination summary and a city approximation flag where needed.

## 4. Proposed eight tool schemas

Use the fields of `Filters` inline where indicated. All success objects add `ok:true` at the top level alongside the listed fields. Thus `confirmation_id` and `order_id` remain directly accessible. All failures use section 6.

| Tool | Input object | Success fields | Behavior |
| --- | --- | --- | --- |
| `search_restaurants` | `{...Filters, city?:City, cuisine?:string, restaurant_name?:string, sort?:Sort, is_open?:boolean, min_rating?:number[0..5], open_only?:boolean, limit?:int[1..20], offset?:int>=0}` | `{restaurants:Match[], total_matches:int>=0, approximate_location:boolean}` | Default to profile city, open only, limit 10, offset 0. Rank eligible restaurants by rating descending then ID |
| `get_menu` | `{restaurant_id:RestaurantId, ...Filters}` | `{restaurant:Restaurant, dishes:Dish[], approximate_location:boolean, distance_km:number, eta_minutes:int or null}` | Return compatible dishes by ID. A closed listing can be inspected with its flag, never ordered |
| `add_to_cart` | `{dish_id:DishId, quantity?:int[1..99], action?:EditAction, replace_dish_id?:DishId, limits?:Limits, request_id?:UUID}` or `{"action":"clear"}` | `{cart:Cart}` | Default add one. Derive restaurant and price from the dish. Return the complete updated cart |
| `view_cart` | `{}` | `{cart:Cart}` | An empty cart has no restaurant or ETA, zero total and an empty item array |
| `preview_order` | `{limits?:Limits}` | `Preview` | Revalidate current cart, persist the snapshot and issue a short-lived ID. No order yet |
| `place_order` | `{confirmation_id:Secret, approval:"yes", additional_confirmation_id?:Secret}` | `{state:"placed", order:Order, order_id:OrderId}` or `Challenge` | Submit an explicit affirmative decision each time. Only a placed result represents a purchase |
| `track_order` | `{order_id:OrderId}` | `{order:Order}` | Resolve due status changes before returning the owned order |
| `cancel_order` | `{order_id:OrderId}` | `{order:Order}` | Atomically cancel while still PLACED or ACCEPTED. Repeating cancellation returns the cancelled order |

**Filters.** Match trimmed query text against restaurant or dish names in search and dish names in menus. Restrict results to the profile city. For a different city return `CITY_MISMATCH` so the address can be corrected. Apply diet, allergens, spice, price and ETA together to each candidate dish. Require at least one passing dish per restaurant. `max_price` is an inclusive unit price, `min_rating` is a restaurant rating. Match ETA is the fastest qualifying dish and `min_price` the cheapest qualifying dish, possibly different dishes. Confirm both against the selected line before promising an ETA. No matches returns a successful empty list. Invalid ranges are errors. Explicit `is_open` takes priority over `open_only`. Supply limits inline or in `limits`. The tightest combination wins. Cuisine is case-insensitive text. Use a known catalogue spelling to get matches.

**Constraints.** Optional limits only tighten stored restrictions. Search and menu calls are read-only. Carry request limits into the first write and persist them with the cart through preview and placement. The agent supplies these from the user's request. A caller who omits them still faces every profile rule. A tool cannot infer an unreported verbal constraint in an external client. In Phase 5A the two optional spice bounds in `limits` extend existing inputs so a conversation's spice preference can be enforced at checkout. Omitting them preserves existing behavior. The cart keeps its tightest saved bounds until emptied.

**Edits.** `add` increments, `set` requires an absolute quantity on an existing line, `remove` deletes that line with no quantity, `replace` requires `replace_dish_id` for the old line and uses `dish_id` as the new choice. Preserve old quantity unless supplied. Reject irrelevant arguments, identical replacements, mixed restaurants, and any combined quantity over 99. Validate the proposed whole cart before writing. A failed swap leaves it intact. An optional per-user request UUID deduplicates retries of the same edit. Reject reuse with a different payload. These actions support M4 without introducing a ninth tool. Send only `{"action":"clear"}` to empty the cart explicitly. It accepts no request UUID. REST exposes clear via DELETE.

## 5. Proposed confirmation exchange

1. Call `preview_order({})`. Show the lines, total, ETA, destination summary and expiry. The server binds a random ID to this user and exact snapshot for five minutes. A new preview supersedes the old one.
2. After the user's yes, call `place_order({"approval":"yes","confirmation_id":"<preview-id>"})`. A valid total up to and including ₹2,000 can now be placed. A larger total returns `state="additional_confirmation_required"`, a new single-use challenge and the total. No order exists at this point.
3. Display the amount again and request a **second, distinct approval**. Only then call `place_order({"approval":"yes","confirmation_id":"<preview-id>","additional_confirmation_id":"<challenge-id>"})`. A duplicate first call cannot serve as the second. A forged challenge on the first call cannot skip a step. The original deadline still applies.
4. Consume both credentials and create exactly one order atomically. Expiry, changed contents, changed profile, invalid prices or closure require a new valid preview. A confirmation can never override budget or safety. See [security design](SECURITY_DESIGN.md) for locking, human consent and external-client trust limits.

The explicit `approval` assertion is a Phase 3 engineering decision to reject possession of an ID alone. The organizer requires a valid unexpired ID and a separate question above ₹2,000. The proposed second request uses the same tool. No assertion overrides prices, restrictions, ownership or expiry. An external client is responsible for asking the person. Genie must gate calls on a new user event per prompt.

## 6. Proposed errors

A domain failure returns an object with `ok:false` and `error:{code:string,message:string,retryable:boolean,field?:string,details?:object}`. Example payload

```json
{"ok":false,"error":{"code":"BUDGET_EXCEEDED","message":"Reduce the quantity or choose a lower-priced dish.","retryable":false,"details":{"total":686,"budget":500,"difference":186}}}
```

| Condition | Stable codes | Proposed REST status |
| --- | --- | --- |
| Invalid fields or unmet input conditions | `INVALID_INPUT`, `UNKNOWN_ALLERGEN` | 422 |
| Missing, invalid or expired bearer | `UNAUTHORIZED` | 401 with bearer challenge |
| Disallowed origin or insufficient scope | `FORBIDDEN` | 403 |
| Absent or other user's resource | `NOT_FOUND` | 404 |
| Diet, allergen, spice or budget failure | `DIET_CONFLICT`, `ALLERGEN_CONFLICT`, `SPICE_CONFLICT`, `BUDGET_EXCEEDED` | 409 |
| Availability and cart conflicts | `CITY_MISMATCH`, `RESTAURANT_CLOSED`, `ETA_EXCEEDED`, `EMPTY_CART`, `MIXED_RESTAURANTS`, `EDIT_CONFLICT` | 409 |
| Invalid, foreign, expired, consumed or stale ID | `INVALID_CONFIRMATION`, `PREVIEW_EXPIRED`, `PREVIEW_CHANGED` | 409 |
| Late cancellation | `CANNOT_CANCEL` | 409 |
| Throttled or transient failure | `RATE_LIMITED`, `TEMPORARILY_UNAVAILABLE` | 429 or 503 |

Use a single generic invalid-confirmation response for unknown or foreign IDs. Explain expiry or changes only to the owner. No IDs, secrets, database messages or raw model output in errors. Only transient errors may be retryable. Never auto-retry an uncertain mutation. Reconcile with cart or order history first.

For MCP, enforce HTTP authentication and origin checks before tool execution. Preserve SDK JSON-RPC errors for protocol failures, including unknown methods. A tool-level business error uses `isError:true` with the error object in the text result and structured payload where supported. Include the error variant in each advertised structured schema. A high-value challenge is a successful continuation, never an error or a placed order.

## 7. Application HTTP routes

### Implemented in Phase 2

Only the evaluator contract is official. The other routes and the field names below are local choices. Open `/docs` or `/openapi.json` on a running instance for the current request schemas.

| Method and path | Access and request | Success |
| --- | --- | --- |
| `GET /health` | Public liveness probe | 200 with status `ok` |
| `GET /ready` | Public database and table checks | 200 with status `ready` when both catalogue tables have data, otherwise 503 |
| `POST /api/auth/signup` | Public. Email, password of 8–256 characters and nested `profile` | 201 with `user`, `access_token` and `token_type` bearer |
| `POST /api/auth/login` | Public. Email and password | 200 with the same member token shape |
| `GET /api/auth/me` | Member or evaluator bearer | 200 with own `id`, `kind` and nullable `email` |
| `GET /api/profile` or `GET /api/me` | Member or evaluator bearer | 200 with own profile |
| `PUT /api/profile` | Member bearer and full profile | 200 with updated profile and incremented version |
| `PATCH /api/me` | Member bearer and at least one profile field | 200 with updated profile. Update all location fields together |
| `POST /api/eval/token` | Public. Exactly the four fields in section 1 | 200 and only `token` |

Member profiles require `address`, `city`, `lat`, `lng`, `diet`, `allergens` and `budget`. Latitude and longitude are numbers within ±90 and ±180. Budgets are positive integer INR up to 2,147,483,647. Diet values follow section 1. Known tags are lowercased and deduplicated, with spaces and hyphens mapped to underscores. The city is trimmed and normalized to a supported spelling. The server returns `version` and `approximate_location`. Evaluator addresses are null with estimated coordinates. Identity views and commerce accept both bearer purposes. A member token is required to change the profile.

Failures follow section 6. Invalid input returns 422 `INVALID_INPUT`, duplicate normalized email returns 409 `EMAIL_TAKEN`, invalid credentials or the wrong bearer purpose returns 401 `UNAUTHORIZED`, missing catalogue data returns 503 `CATALOGUE_UNAVAILABLE`. The rate limiter returns 429 `RATE_LIMITED`. See [PowerShell examples](PHASE_2_REPORT.md).

### Implemented commerce REST routes

All routes below require a verified member or evaluator bearer. The owner comes from the token. Successful calls return HTTP 200 with `ok:true`. Input validation errors return 422. The [flow guide](COMMERCE_FLOW.md) describes policy, locking and consent.

| Method and path | Request → result |
| --- | --- |
| `GET /api/restaurants`, `GET /api/restaurants/{restaurant_id}/menu` | Search or menu filters → the matching tool payload |
| `GET /api/cart`, `POST /api/cart/items` | Read or edit using cart tool fields → cart |
| `DELETE /api/cart/items/{dish_id}`, `DELETE /api/cart` | Remove one item or clear all lines → current cart |
| `POST /api/orders/preview`, `POST /api/orders` | Empty object or optional limits → preview. Approval payload in section 5 → challenge or placed order |
| `GET /api/orders`, `GET /api/orders/{order_id}` | Own order history or single status → order list or order |
| `POST /api/orders/{order_id}/cancel` | Owned ID → updated order |


#### REST field mapping

- For GET queries flatten `limits` into `diet`, repeated `exclude_allergens`, `max_total` and `max_eta_minutes`. Both search and menu also accept `dish_id`, `dish_name`, `query`, `veg_only`, `min_price`, `max_price`, `min_spice` and `max_spice`. Set equal spice bounds for an exact value. Name and query fields use case-insensitive substring matching. A dish ID outside the requested menu gives 404.
- Search additionally accepts `restaurant_name`, `city`, `cuisine`, `min_rating`, `sort` (rating, price, eta or distance), `limit`, `offset`, `open_only` and `is_open`. Explicit `is_open` takes precedence. By default return only open restaurants. Set `open_only=false` to see both states. Every match includes a qualifying `example_dish`.
- Phase 5C engineering extension. Optional `sort=distance` ranks all eligible restaurants by `example_dish.distance_km` ascending, then restaurant ID, before pagination. Each dish has the same straight-line distance for the same restaurant and pin. Menus include `distance_km` even with no matches and `eta_minutes` as the fastest qualifying estimate or null. `approximate_location` distinguishes the city-only evaluator origin. Official inputs and eight tool names are unchanged.
- Dish views add `distance_km`, `travel_minutes` and `estimated`. Cart views include `subtotal`, a nested `estimate`, effective `limits` and a nullable `blocked_by` reason. A preview adds a structured restaurant and `guardrails_passed`. A preview accepts `{}`. For writes send tighter restrictions inside `limits`.
- `POST /api/cart/items` uses section 4 edits. Clear is a separate REST operation. The MCP adapter dispatches an explicit clear action through `add_to_cart` without a ninth tool. Cart and approval errors never return raw IDs from other accounts.
- Tracking returns `order.events` with status and UTC `occurred_at`. History returns `orders` ordered newest first, with `limit` 1–50 (default 20) and `offset`. Reads apply due transitions. A high-value challenge uses HTTP 200 and a distinct `state`.
- A budget error includes `error.details.total`, `budget` and `difference`. Allergen errors include only conflicting tags. Unknown or foreign resources use 404, invalid approval IDs use 409, and a missing ID or missing `approval:"yes"` uses 422. See [typed schemas](../backend/app/schemas/commerce.py) and the running `/openapi.json` for exact REST fields.

### Implemented Genie routes

The [web client](FRONTEND_ARCHITECTURE.md) uses a member bearer. Its REST browsing and direct cart controls share the authenticated Commerce state. Chat shopping and all web checkout approvals use the coordinator. The public prompt adds `profile_version` so the browser can reject a quote after preference edits. The field is additive. Older prompts without this field require a fresh preview in this UI. The configured web origin can now preflight DELETE for existing cart routes.

The browser route `/mcp` is the developer guide on the frontend origin. On the API origin `/mcp` remains the official authenticated Streamable HTTP transport.

Under `/api/chat/conversations`, POST creates, GET lists, GET and PATCH `/{cid}` retrieve and rename, POST `/{cid}/messages` returns JSON, POST `/{cid}/stream` streams the same execution, and GET `/{cid}/orders/{order_id}/stream` tracks status. Authenticate with a member token. Development also accepts evaluator bearers. The [chat contract](CHAT_API.md) covers turn UUIDs, prompt-bound replies, events and failures. The browser sees the displayed quote and public prompt ID. Only the coordinator has access to private checkout proofs within Genie.

### Phase 6B application extensions

These are implemented engineering choices. The official token contract and eight MCP schemas are unchanged. `GET /api/me/memory`, `PATCH /api/me/memory` and `DELETE /api/me/memory` use the member bearer and the [typed memory contract](PREFERENCE_MEMORY.md). `GET /api/genie/status` requires an authenticated reader and returns `{"state":"available","retry_after_seconds":0}` or a [documented availability state](PROVIDER_RELIABILITY.md). Voice and Hinglish use [existing chat routes](CHAT_API.md). External clients need none of these extensions.

## 8. Proposed walkthrough using v1

The examples below use the ₹500 profile in section 1. The [Phase 4 report](PHASE_4_REPORT.md) separates observed results from examples. See the [Phase 3 report](PHASE_3_REPORT.md) for REST measurements using an ₹800 profile.

| Call or event | What to verify |
| --- | --- |
| `search_restaurants({"cuisine":"South Indian"})`, then `get_menu({"restaurant_id":"R001"})` | Bengaluru has open R001. D0001 is veg, costs ₹343, has no recorded tags and needs 10 minutes plus travel |
| `add_to_cart({"dish_id":"D0010"})` | The dish lists peanut. Expect `ALLERGEN_CONFLICT` and an empty cart |
| `add_to_cart({"dish_id":"D0001"})`, then `view_cart({})` | One line, quantity one, total ₹343 |
| `add_to_cart({"dish_id":"D0001","action":"set","quantity":2})` | ₹686 exceeds ₹500. Expect `BUDGET_EXCEEDED` and the original quantity |
| `preview_order({})`, pause for yes, then `place_order({"approval":"yes","confirmation_id":"<returned-id>"})` | No order before yes. After approval there is one owned order for ₹343. Reusing the ID fails |
| `track_order({"order_id":"<returned-order>"})`, then `cancel_order({"order_id":"<returned-order>"})` | Confirm ownership and cancel within the proposed window. Test delivery separately with an uncancelled order |
