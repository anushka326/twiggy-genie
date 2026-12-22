# Phase 3 • Commerce, guardrails and simulated delivery

The REST implementation uses the existing FastAPI application, SQLAlchemy sessions, PostgreSQL catalogue and signed user identity. [The brief](../PROBLEM_STATEMENT.md) defines M1–M6, the test-user API, MCP names and ordering invariants. The [API contract](API_CONTRACT.md) and [commerce flow guide](COMMERCE_FLOW.md) document local choices, diagrams, request shapes, pricing, ETA, approval stages and the simulator.

## What changed

| Location | Work |
| --- | --- |
| [Commerce models](../backend/app/models/commerce.py), [Alembic revision](../backend/migrations/versions/0002_commerce.py), [migration environment](../backend/migrations/env.py) | Seven new tables and migration registration. The foundation revision is unchanged |
| [Typed schemas](../backend/app/schemas/commerce.py), [REST routes](../backend/app/api/commerce.py) | Public request validation, restricted catalogue projections, order receipts and authenticated route adapters |
| [Policy](../backend/app/guardrails/commerce.py) | Diet intersections, tag exclusions, Haversine travel, availability, ETA caps and integer INR totals |
| [Catalogue](../backend/app/services/catalogue.py), [cart](../backend/app/services/cart.py) | Combined filtering and sorting, cart locking, retries, replacement, clear and revalidation |
| [Checkout](../backend/app/services/checkout.py), [orders](../backend/app/services/orders.py) | Preview snapshots, approval challenges, purchase transaction, event history, tracking and cancellation |
| [Account service](../backend/app/services/accounts.py), [account router](../backend/app/api/accounts.py), [application](../backend/app/application.py), [settings](../backend/app/core/config.py), [errors](../backend/app/core/errors.py) | Profile-change invalidation, shared owner identity, readiness, configurable timings and structured error details |
| [Policy tests](../backend/tests/test_policy.py), [commerce tests](../backend/tests/test_commerce.py), [database checks](../backend/tests/test_database.py), [live verifier](../scripts/verify_commerce.py) | Pure checks, isolated PostgreSQL tests, expanded table inventory and a real HTTP race |
| [README](../README.md), [architecture](../ARCHITECTURE.md), [plan](../IMPLEMENTATION_PLAN.md), [checklist](../REQUIREMENTS_CHECKLIST.md), [security](SECURITY_DESIGN.md), [environment example](../.env.example) | Runbook, current behavior, verification and remaining work |

### Database and configuration

Revision `0002_commerce` applied after `0001_foundation` on the existing Supabase `twiggy` schema. It creates `carts`, `cart_items`, `cart_requests`, `confirmations`, `orders`, `order_items` and `order_events`. The reviewed upgrade SQL adds tables and indexes without dropping tables or rewriting existing catalogue or identity data. Receipt rows retain the approved names, quantities and prices. The application has no operation for editing a placed receipt. A database administrator retains normal administrative powers.

No new package or credential is needed. Keep the current private `.env`. Optional settings are `TRAVEL_SPEED_KMH=20`, `CONFIRMATION_TTL_SECONDS=300` and `SIMULATOR_SECONDS=[30,60,120,180]`. These are project defaults. Use positive increasing simulator offsets. Travel time affects ETA only. The demo lifecycle uses the simulator offsets.

## Run locally in PowerShell

From the repository root with the Phase 2 virtual environment and seeded catalogue, use

```powershell
$py = ".\backend\.venv\Scripts\python.exe"
& $py -m alembic -c backend/alembic.ini upgrade head
& $py -m pytest backend/tests -q -ra
& $py -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --no-access-log
```

Only start Uvicorn if another instance is not already running. To reload changed code, first stop your existing server in its terminal with Ctrl+C. For a fresh machine follow [Phase 2 setup](PHASE_2_REPORT.md). The standard test suite uses temporary schemas, a single PostgreSQL connection and an outer rollback. `TEST_DATABASE_URL` can point to a separate database. Never run development checks against production.

### Endpoints and Phase 4 service map

All eleven routes take `Authorization: Bearer <token>`. Identity comes from the authenticated subject. No cart or order API accepts a caller-selected owner.

| REST | Service or future tool |
| --- | --- |
| `GET /api/restaurants` | `catalogue.search_restaurants` |
| `GET /api/restaurants/{restaurant_id}/menu` | `catalogue.get_menu` |
| `GET /api/cart` | `cart.view_cart` |
| `POST /api/cart/items` | `cart.add_to_cart` with add, set, remove or replace |
| `DELETE /api/cart/items/{dish_id}` | `cart.add_to_cart` with remove |
| `DELETE /api/cart` | `cart.clear_cart` |
| `POST /api/orders/preview` | `checkout.preview_order` |
| `POST /api/orders` | `checkout.place_order` |
| `GET /api/orders` | `orders.history` |
| `GET /api/orders/{order_id}` | `orders.track_order` |
| `POST /api/orders/{order_id}/cancel` | `orders.cancel_order` |

The existing account routes continue to work. `POST /api/eval/token` accepts exactly the same profile as before and returns only `token`. Evaluator users can order, read their own profile and track their own receipts. Only member tokens may change stored profile settings.

### Swagger and live verification

1. Visit [Swagger UI](http://localhost:8000/docs). Confirm the Commerce section and check [readiness](http://localhost:8000/ready).
2. Use **Try it out** on `POST /api/eval/token` with the body below. Choose **Authorize** and enter the returned token in the HTTP bearer field. Keep tokens and confirmation IDs out of screenshots.
3. Search South Indian restaurants in Bengaluru, open the R001 menu, and submit an edit for an actual dish. Check the cart, preview the quote and review the total.
4. Test missing approval before the valid placement. Use the original preview ID and the literal `approval` value `yes` after approving. For a challenge, stop, show the amount again, and submit both IDs after another decision.
5. Read the returned order and timeline. Create a second order and cancel before PREPARING. To repeat all live checks including concurrency run the following in another terminal. This creates **two evaluator accounts and two simulated orders** in the configured development database. It does not collect any money.

```powershell
.\backend\.venv\Scripts\python.exe -X utf8 -u scripts/verify_commerce.py --development
```

For an interactive walkthrough, run the following commands instead. Do not include secrets in command literals.

```powershell
$base = 'http://localhost:8000/api'
$body = @{diet='veg'; allergens=@('peanut'); city='Bengaluru'; budget=800} | ConvertTo-Json
$auth = Invoke-RestMethod -Method Post -Uri "$base/eval/token" -ContentType 'application/json' -Body $body
$headers = @{Authorization="Bearer $($auth.token)"}
$common = @{Headers=$headers; ContentType='application/json'}
$found = Invoke-RestMethod @common -Uri "$base/restaurants?cuisine=South%20Indian&query=dosa"
$found.restaurants | Select-Object restaurant, matching_dishes
$menu = Invoke-RestMethod @common -Uri "$base/restaurants/R001/menu"
$dish = $menu.dishes | Where-Object id -EQ 'D0001'
$dish | Select-Object id,name,price,prep_minutes,eta_minutes
$add = @{dish_id=$dish.id} | ConvertTo-Json
$cart = Invoke-RestMethod @common -Method Post -Uri "$base/cart/items" -Body $add
$edit = @{dish_id=$dish.id; action='set'; quantity=2} | ConvertTo-Json
$cart = Invoke-RestMethod @common -Method Post -Uri "$base/cart/items" -Body $edit
(Invoke-RestMethod @common -Uri "$base/cart").cart
$preview = Invoke-RestMethod @common -Method Post -Uri "$base/orders/preview" -Body '{}'
$preview.cart
$preview.destination_summary
if ((Read-Host 'Approve the displayed order? Type yes') -ceq 'yes') {
    $decision = @{confirmation_id=$preview.confirmation_id; approval='yes'}
    $result = Invoke-RestMethod @common -Method Post -Uri "$base/orders" -Body ($decision | ConvertTo-Json)
    if ($result.state -eq 'additional_confirmation_required') {
        if ((Read-Host "Approve the high total of INR $($result.total) again? Type yes") -ceq 'yes') {
            $decision.additional_confirmation_id = $result.additional_confirmation_id
            $result = Invoke-RestMethod @common -Method Post -Uri "$base/orders" -Body ($decision | ConvertTo-Json)
        }
    }
    if ($result.state -eq 'placed') {
        $orderUrl = "$base/orders/$($result.order_id)"
        (Invoke-RestMethod @common -Uri $orderUrl).order
        (Invoke-RestMethod @common -Uri "$base/orders").orders
    }
}
```

To check cancellation interactively while the chosen order is still PLACED or ACCEPTED, use `Invoke-RestMethod @common -Method Post -Uri "$orderUrl/cancel"`. For the exact threshold use a **fresh** Bengaluru evaluator with a ₹3,000 budget, no dairy exclusion, and D1354 (Fruit Custard at ₹100). Twenty units total ₹2,000. Twenty-one units total ₹2,100. An ordinary ₹800 profile remains capped at ₹800 even with two approvals.

## Verification evidence

### Automated tests

The full Windows command `backend\.venv\Scripts\python.exe -m pytest backend/tests -q -ra` passed **55 tests in 451.21 seconds** on the first complete Phase 3 run. There were **zero failures, errors and skips**. This includes the 27 Phase 2 tests (with the expected table inventory extended for revision 0002), 19 new policy tests and nine new PostgreSQL commerce tests. A separate run of the 19 policy tests passed in 0.20 seconds. Those tests are included in the overall 55. The independent live HTTP concurrency check below is separate.

The suite checked combined search filters, deterministic ETA, exact and invalid quantities, all four diets, unknown metadata, cart edits, replay, supersession, expiry of both stages, forged or foreign IDs, ₹2,000 and ₹2,100 checkout, price and restriction changes, restaurant closure, frozen receipts and owner isolation. A fresh SQLAlchemy session with an injected later clock reconstructed all five delivery events. Cancellation in ACCEPTED was repeatable. Cancellation in PREPARING and DELIVERED failed. No client can inject a clock through REST.

### Live requests to the development server

The live verification script ran against the restarted loopback Uvicorn instance using the existing development Supabase database. Swagger HTML included its UI bundle marker. OpenAPI listed the new routes. Health and readiness returned HTTP 200. Two fresh evaluator profiles used the same Bengaluru, veg, peanut exclusion and ₹800 cap.

| Observed action | Actual result |
| --- | --- |
| Search South Indian with query `dosa` | Two restaurants. R001 Chaat Hub 1 matched seven dishes |
| Read R001 menu | D0001 Mysore Masala Dosa ₹343. 8.734 km, 27 travel minutes, 10 prep minutes, 37 estimated minutes |
| Direct adds of D0010, D0002 and D0305 | 409 `ALLERGEN_CONFLICT`, `DIET_CONFLICT` and `RESTAURANT_CLOSED` respectively |
| Add D0001 and set quantity two | Cart ₹686. Adding another returned 409 `BUDGET_EXCEEDED` with total ₹1,029, cap ₹800 and excess ₹229. Cart stayed at ₹686 |
| Other user's cart and forged owner | Second cart empty. Supplied owner field rejected with 422 |
| Preview and invalid placement | Preview 200. Missing ID and ID without explicit approval both 422. Other user's attempt 409 |
| Two HTTP clients place concurrently | One placed response, one 409 `INVALID_CONFIRMATION`. History contained one order. Cart cleared |
| Reuse consumed ID | 409 `INVALID_CONFIRMATION` |
| Other user's tracking and cancellation | Both 404 `NOT_FOUND` |
| First order tracking | Persisted PLACED and ACCEPTED events observed |
| Separate order cancellation | Second order placed and cancelled with HTTP 200 and CANCELLED status |

## Walkthrough and remaining work

- **Why code controls checkout.** A language model cannot serialize two transactions. Locking, snapshot comparison, one-time use and a unique confirmation constraint protect the final database write.
- **What counts as consent.** The explicit assertion is an engineering choice for REST. The server verifies the caller and approval stage. It cannot observe a person behind an external assistant. Future Genie must show the exact quote, wait for the next authenticated affirmative turn and repeat this interaction for the challenge.
- **What is estimated.** City centroids, constant-speed travel, parallel cooking and accelerated timestamps are assumptions. Status advances on access, with persisted events. There is no live push yet.
- **What remains.** Supabase round-trip time can make integration tests slow. The service assumes a small v1 catalogue. The future MCP server must validate the MCP audience, expose exactly eight tools at `/mcp`, adapt the typed schemas and test with a real client. Agent consent handling, safe UI rendering, LLM integration, M6 and deployment are separate phases.
