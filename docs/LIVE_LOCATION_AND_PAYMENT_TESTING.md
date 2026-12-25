# Live location, payment audit and personal testing

25 December 2026 · Local verification with synthetic accounts. [See the Pune measurements](PUNE_LOCATION_RESULTS.md), [personal cases](MANUAL_TESTING_GUIDE.md#l-pune-location-and-simulated-checkout) and [results tracker](MANUAL_TEST_RESULTS.csv).

## Can the app move money?

**No.** In this repository checkout creates a simulated food order. No bank-link button, gateway, vendor payment account, transfer API or fake transaction state was found. The amount shown is the total of verified catalogue prices and quantities. A preview and a receipt do not authorize a debit. There is no need to supply bank details, card information, PINs or OTPs. Never put these in an address or message either.

| Area examined | Finding |
| --- | --- |
| [Account](../frontend/src/Account.tsx), [cart](../frontend/src/Shell.tsx), [chat review](../frontend/src/ChatParts.tsx), [orders](../frontend/src/Orders.tsx), landing, developer hub, all other UI sources and [request client](../frontend/src/api.ts) | No bank connection, payment form, cash transfer, card widget, payment redirect or provider SDK. No control needed removal. Checkout now reads **Demo payment — no real money will be deducted.** It explains there is no delivery. Tracking labels the simulation. |
| [Order coordinator](../backend/app/agent/checkout.py), [REST](../backend/app/api/commerce.py), [server checkout](../backend/app/services/checkout.py), [order simulation](../backend/app/services/orders.py), MCP and guardrails | Authentication, ownership, cart contents, expiry, amount, current profile and extra approval above ₹2,000 are checked on the server. No payment verification, settlement or refund runs. The app cannot produce a genuine payment success or decline. |
| [Foundation](../backend/app/models/foundation.py), [commerce](../backend/app/models/commerce.py), chat models and migrations | No bank-account or payment records, real or synthetic. There are restaurant and dish records, carts, approval data, simulated orders, line items and events. No fields request financial credentials. Free-text fields can persist what you type. |
| Server and browser configuration, dependencies, [API contract](API_CONTRACT.md), [tool schemas](mcp-tools.json) | No banking credentials required, payment endpoint, webhook, payment SDK or financial API client found. Only environment variable names were checked. Groq is a planner. The authenticated MCP server executes commerce tools. Existing token and eight-tool contracts stay unchanged. |

The browser test monitored page requests through signup, profile changes, searches, review, placement and cancellation. Only the two loopback app origins were observed. This is application-level evidence, not a device-wide network capture. The backend checkout code contains no banking request. A fabricated payment-success field cannot replace a valid preview. No financial transaction was attempted.

### Possible later Razorpay Test Mode

Only after separate approval, create an isolated test configuration with Razorpay test keys, keep secrets server-side and calculate the amount from a current server quote. Create a provider order and bind it to the member, currency, amount and quote version. Use the test checkout, verify the returned signature on the server against the server’s order reference and verify payment status before recording success. Implement explicit failed, cancelled, pending and captured states with idempotency, replay tests and reconciliation. Test duplicate callbacks, out-of-order events and expired or changed carts. A hosted webhook would require HTTPS, raw-body signature validation, a separate secret and event deduplication. Keep payment status separate from both order consent gates and preserve the official MCP contract. Vendor payouts would be a separate project. See [Razorpay Standard Checkout](https://razorpay.com/docs/payments/payment-gateway/web-integration/standard/integration-steps/) and [webhook validation](https://razorpay.com/docs/webhooks/validate-test/). None of this is enabled here.

## Start locally

For an existing checkout, preserve the root private `.env`. The development database was already seeded and migrated to `0004_food_memory`. These startup commands need no new migration or payment secret. For a fresh machine complete [first setup](../README.md#run-the-backend-on-windows) first. If both services are already up, use the health checks without starting duplicate listeners.

**PowerShell 1** runs the backend.

```powershell
Set-Location 'D:\Projects1\twiggy-genie\twiggy-genie'
.\backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --no-access-log
```

**PowerShell 2** checks the API and starts the website.

```powershell
Set-Location 'D:\Projects1\twiggy-genie\twiggy-genie'
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:8000/ready
Set-Location frontend
npm.cmd run dev
```

Look for `ok` and `ready`. Open [the website](http://localhost:5173) with localhost as the exact web origin. A phone visiting a laptop’s LAN HTTP address is not equivalent to localhost on the phone. Use a trusted HTTPS deployment for remote testing.

## Use a real location safely

1. Use [signup](http://localhost:5173/signup) or [Preferences](http://localhost:5173/profile). The city in the desktop header and **Edit location** in Discover and restaurant menus open the same form. Enter a supported city and your own area in Delivery address. No street, pin code or building is invented.
2. Check that OS location services are enabled. In the browser’s site controls set Location to Ask. Choose **Use my current location**, then **Allow**. There is no lookup on load or continuous tracking. A prior decision can suppress the prompt. The device or browser may use its own positioning services.
3. [The pin component](../frontend/src/DeliveryPin.tsx) calls `navigator.geolocation.getCurrentPosition` once per click with high accuracy requested, no cached reading requested and a 12-second device timeout. A 20-second UI limit covers waiting for the permission prompt. Inspect latitude and longitude rounded to five decimal places and reported accuracy in metres. Values above 1,000 m or unavailable accuracy trigger a caution. Decimal precision alone cannot establish accuracy.
4. **Discard reading** keeps the existing fields. **Use these coordinates** copies them to the form for editing. Only **Save preferences** or **Create account** sends them to Twiggy. A real save persists the profile in the configured database, which may be development Supabase. Choose synthetic inputs if you prefer. A fresh reading does not change the selected city, typed address, diet, budget or exclusions.
5. On denial, unavailable positioning, failure or timeout, use decimal Latitude and Longitude manually. For example choose Pune, enter `Shivajinagar test, Pune`, `18.5308` and `73.8475`. Review the numbers and save. Cancelled, superseded or late callbacks cannot overwrite a manual edit.
6. Follow **See nearest restaurants**. The server computes approximate straight-line distances from the saved pin to synthetic competition locations. Restaurant pictures are representative. No estimate includes real traffic. [Actual results](PUNE_LOCATION_RESULTS.md) show availability under the stated test profile.
7. In Genie send `Show nearby restaurants.`. Expand the actual MCP search. After a move, select **Refresh nearby suggestions** on the most recent recommendation or send the same prompt again. Old chat text remains historical. Outdated recommendation cards hide their estimates and disable Add. Previous option references are dropped on the next turn. Profile saves invalidate old approvals, recheck the cart and refresh discovery. A new review is mandatory.

**Privacy decision.** The archive provides restaurant coordinates and cities but no street mapping. The app compares a candidate pin locally with the rounded mean of each city’s restaurant pins, using a ±0.5° box per axis. This is a rough consistency warning, not a municipal boundary or reverse geocoder. A valid outlying pin can still be saved for simulation. The [public Nominatim policy](https://operations.osmfoundation.org/policies/nominatim/) excludes personal or confidential submissions and has shared usage limits. A real home pin is sensitive, so no third-party geocoder was added. Twiggy makes no external address lookup. It keeps saved profile coordinates out of planner context, MCP arguments, app console output and URLs. Do not type private details in chat. See [browser geolocation requirements](https://developer.mozilla.org/en-US/docs/Web/API/Geolocation/getCurrentPosition).

## Personal test sequence

Every link below opens the specific test with route, required profile, exact input, success and failure criteria, API or database evidence and screenshot directions. Use the **L** member defined at L03, separate from any prior test member. Follow L01–L28 in order, then the three extra safety checks. Use the ID as your screenshot filename. Keep the evidence private. Mask email, real locations, addresses, browser headers, IDs and all tokens. Do not share a raw network export. All 31 new rows in [the CSV](MANUAL_TEST_RESULTS.csv) are **NOT_RUN** until you run them. The two payment rows verify transparent absence of payment processing and safe cancellation.

| Personal test | Action | Route | Check or prompt |
| --- | --- | --- | --- |
| [L01](MANUAL_TESTING_GUIDE.md#l01--start-the-app) | Start the app | `/login` | Login loads and both API checks respond |
| [L02](MANUAL_TESTING_GUIDE.md#l02--register-a-test-member) | Register a test member | `/signup` | The profile step opens without asking for a pin, bank or microphone permission |
| [L03](MANUAL_TESTING_GUIDE.md#l03--pune-baseline) | Pune baseline | `/signup` | Genie opens with the correct diet, exclusion and budget |
| [L04](MANUAL_TESTING_GUIDE.md#l04--location-permission) | Location permission | `/profile` | A previously undecided browser asks only after the click |
| [L05](MANUAL_TESTING_GUIDE.md#l05--review-real-location) | Review real location | `/profile` | A reading and accuracy or explicit unknown accuracy appear |
| [L06](MANUAL_TESTING_GUIDE.md#l06--save-or-keep-a-test-pin) | Save or keep a test pin | `/profile` | Copied values are unsaved until the final button |
| [L07](MANUAL_TESTING_GUIDE.md#l07--find-the-nearest-venue) | Find the nearest venue | `/discover?sort=distance` | Dosa Point 35 is first at 79 m, with 17 matches and a minimum simulated ETA of 11 minutes. |
| [L08](MANUAL_TESTING_GUIDE.md#l08--move-to-kothrud) | Move to Kothrud | `/profile` | Dragon Point 83 leads at about 1.6 km |
| [L09](MANUAL_TESTING_GUIDE.md#l09--compare-distances-and-eta) | Compare distances and ETA | `/restaurant/R083` | R083 is 1.638 km away and starts at 15 min |
| [L10](MANUAL_TESTING_GUIDE.md#l10--ask-genie-for-nearby-food) | Ask Genie for nearby food | `/chat` | `Show nearby restaurants.` |
| [L11](MANUAL_TESTING_GUIDE.md#l11--read-the-mcp-trace) | Read the MCP trace | `/chat/{cid}` | The old Add action is disabled |
| [L12](MANUAL_TESTING_GUIDE.md#l12--add-an-eligible-item) | Add an eligible item | `/restaurant/R077` | One line at ₹114, with 33 min simulated ETA for the L pin. |
| [L13](MANUAL_TESTING_GUIDE.md#l13--edit-the-quantity) | Edit the quantity | `/chat` | `Quantity do kar do.` |
| [L14](MANUAL_TESTING_GUIDE.md#l14--check-the-peanut-exclusion) | Check the peanut exclusion | `/restaurant/R077` | D1901 is excluded because of peanut |
| [L15](MANUAL_TESTING_GUIDE.md#l15--check-vegetarian-enforcement) | Check vegetarian enforcement | `/chat` | `Chicken please` |
| [L16](MANUAL_TESTING_GUIDE.md#l16--check-the-budget) | Check the budget | `/chat` | `Quantity 5 kar do.` |
| [L17](MANUAL_TESTING_GUIDE.md#l17--preview-only) | Preview only | `/chat/{cid}` | Two D1912, ₹228 and 33 min |
| [L18](MANUAL_TESTING_GUIDE.md#l18--check-payment-success-claims) | Check payment success claims | `/chat/{cid}` | The exact demo notice is present |
| [L19](MANUAL_TESTING_GUIDE.md#l19--check-abandoned-checkout) | Check abandoned checkout | `/chat/{cid}` | Stopping checkout creates no order or transaction and leaves the cart intact |
| [L20](MANUAL_TESTING_GUIDE.md#l20--confirm-the-simulation) | Confirm the simulation | `/chat/{cid}` | Exactly one simulated receipt for ₹228 |
| [L21](MANUAL_TESTING_GUIDE.md#l21--check-supabase) | Check Supabase | `/orders/{id}` | One D1912 line with quantity 2, unit price ₹114, total ₹228, consumed approval and at least one lifecycle event. |
| [L22](MANUAL_TESTING_GUIDE.md#l22--watch-delivery-progress) | Watch delivery progress | `/orders/{id}` | The simulator progresses to Delivered |
| [L23](MANUAL_TESTING_GUIDE.md#l23--cancel-another-order) | Cancel another order | `/restaurant/R077 → /orders/{id}` | Second order becomes Cancelled |
| [L24](MANUAL_TESTING_GUIDE.md#l24--verify-preference-memory) | Verify preference memory | `/profile → /chat` | `Order my usual.` |
| [L25](MANUAL_TESTING_GUIDE.md#l25--try-hinglish) | Try Hinglish | `/chat` | `Mujhe 300 rupaye ke andar veg khana chahiye.` |
| [L26](MANUAL_TESTING_GUIDE.md#l26--try-voice-in-and-out) | Try voice in and out | `/chat` | `Show nearby restaurants.` |
| [L27](MANUAL_TESTING_GUIDE.md#l27--provider-recovery) | Provider recovery | `http://localhost:5181/chat` | `Find Pani Puri at Green Cafe 77` |
| [L28](MANUAL_TESTING_GUIDE.md#l28--deny-permission) | Deny permission | `/profile` | Denial text explains manual entry |
| [L29](MANUAL_TESTING_GUIDE.md#l29--outside-or-poor-fix) | Outside or poor fix | `/profile` | The form warns about the unsupported area |
| [L30](MANUAL_TESTING_GUIDE.md#l30--invalidate-an-old-quote) | Invalidate an old quote | `/chat/{cid} → /profile` | Old approval is unavailable |
| [L31](MANUAL_TESTING_GUIDE.md#l31--check-account-isolation) | Check account isolation | `/signup → /profile` | No address, pin, cart, receipts or learned dishes cross accounts. |

### Verify one order in Supabase

1. Use only your own development project. In **Orders** open the specific test receipt and privately copy its UUID from the URL. Confirm the API is actually using that development database. The isolated regression database has different receipts.
2. In the Supabase SQL Editor replace the quoted placeholder with that one test ID. Run this read-only query. No service key, address or user credentials belong in the query or a screenshot.

```sql
SELECT o.restaurant_id, o.status, o.total, o.eta_minutes,
       i.dish_id, i.quantity, i.unit_price, c.stage AS approval_stage,
       (SELECT count(*) FROM twiggy.order_events e WHERE e.order_id = o.id) AS events
FROM twiggy.orders o
JOIN twiggy.order_items i ON i.order_id = o.id
JOIN twiggy.confirmations c ON c.id = o.confirmation_id AND c.user_id = o.user_id
WHERE o.id::text = '<your-test-order-id>';
```

3. For L20 expect R077, D1912, quantity 2, ₹114 each, ₹228 total, and `consumed`. At the Shivajinagar test pin the order estimate was 33 minutes. The command was verified on isolated PostgreSQL. A row proves a simulated purchase only. If no row appears, verify the project, receipt and account in the UI before considering another order.
4. Open the receipt to advance the simulator. Its default milestones are 30, 60, 120 and 180 seconds from placement. A database read alone does not advance it. The default cancellation window covers Placed and Accepted. Use a different order for L23 so the first receipt remains available for preference memory.

## Evidence and release checks

| Automated check | Measured result |
| --- | --- |
| Backend | 187 Pytest passes in 98.30 s. [Location and approval regressions](../backend/tests/test_location_checkout.py) cover changed ETA, stale proof, account isolation, private planner context, outlying coordinates, unsupported city, missing confirmation and replay |
| Frontend | 60 Vitest passes, including [eight new location cases](../frontend/tests/location.test.tsx). TypeScript, ESLint and production build passed |
| Chrome | Seven workflows passed across three runs. [Two new workflows](../frontend/tests/browser/location.spec.ts) used permission emulation and synthetic geolocation. The remaining five include live Groq discovery and approval regressions |
| MCP | 48/48 independent cases passed, zero observed violations. Local `20261225T100137Z-mcp-a86797`. The eight published tool schemas were checked against the server definitions |
| Pilot | [Pune report](PUNE_LOCATION_RESULTS.md) includes each eligible menu, rank order, ETA and three Genie cards. A separate isolated run verified D1901 allergy rejection, D1902 diet rejection, five D1912 servings over budget and two servings placed only after consent. Repeating the usual stopped at another preview |
| Integrity | Six archive members matched byte for byte. Dependency and whitespace checks passed. No change to the dataset, schema or external order contract |

### Screenshots from the running application

The coordinates are synthetic. Chrome’s permission and accuracy settings were emulated. The grey strip in tracking masks the test order ID.

[Review the candidate](screenshots/location/review.png) · [Outside-area warning at 360 px](screenshots/location/outside-mobile.png) · [Discover](screenshots/location/discover.png) · [Restaurant menu](screenshots/location/menu.png) · [Genie recommendation](screenshots/location/genie.png)

![Simulated checkout disclosure](screenshots/location/checkout.png)

![Simulated tracking with identifier masked](screenshots/location/tracking.png)

### Release decision

Ready for a private HTTPS rehearsal after hosting approval. No public deployment was made. Check the real browser permission prompt, location accuracy, mobile layout, microphone and speaker on target hardware. Verify that the host permits first-party geolocation and microphone use, does not log sensitive request bodies and preserves unbuffered chat and tracking. The hosted origin and physical GPS accuracy have not been tested. See the [deployment checklist](DEPLOYMENT_READINESS.md).
