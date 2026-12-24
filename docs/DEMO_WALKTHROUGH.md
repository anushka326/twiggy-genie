# A six-minute Twiggy Genie demonstration

Use the development database and a synthetic member. Purchases are simulated. Keep developer consoles, tokens and personal details off screen. This is a rehearsal, independent of the official evaluation.

## Set up before the clock starts

- Follow [the startup steps](PHASE_5C_REPORT.md#start-and-test). Confirm `/ready` returns `ready`. Open Chrome at 100% zoom. Sign up in advance using **B** from the [manual guide](MANUAL_TESTING_GUIDE.md#profile-key). Save Bengaluru, test pin 12.97160 and 77.59460, vegetarian, peanut and egg excluded, budget ₹3,500. Clear the cart, start a new conversation and log out.
- Open Inspector using [section I](MANUAL_TESTING_GUIDE.md#i-external-mcp-with-inspector) a few minutes before the demo. Connect and check eight tools. The separate evaluator has a ₹500 budget and a city estimate. Keep Inspector on **Tools**. Do not show connection settings, raw IDs or authentication headers.
- These prompts worked in a live Chrome run. Performance and model choices can vary. If the provider slows down, show the trace or use the fallback below.

| Time | Page and action | What to show and say | Coverage |
| --- | --- | --- | --- |
| 0:00–0:35 | Open http://localhost:5173/login and sign in privately. Click **Preferences**. | Point to the diet, exclusions and budget. The selected city and delivery coordinates drive eligibility and estimates. | M1 |
| 0:35–1:15 | Click **Discover → Nearest first**. Search `Chaat Hub 1`. Click **View menu** on R001. | Point out the representative restaurant photo, city, straight-line distance and minimum ETA. Show the separate photos for Mysore Masala Dosa D0001 and Idli Sambar D0005. Mention that street and locality are absent from the catalogue. | M2 |
| 1:15–2:15 | Click **Genie → New conversation**. Send `Find a vegetarian dosa under ₹800 within 45 minutes at Chaat Hub 1`. Open **MCP call** beneath the response. | Show the real `search_restaurants` arguments, timing and result. Read the actual dish ID, tags, image, price and ETA. The verified example was D0020 Masala Dosa at ₹286. A different qualifying dosa is possible. | M3, M4, G1 |
| 2:15–3:05 | Click the recommendation’s **Add** button. Wait for one line. Send `Make it two`. | Expand the trace showing `view_cart` and `add_to_cart`. Show the website cart matching the conversation. D0020 totals ₹572 for two. | M2, M4 |
| 3:05–3:40 | Send `Egg fried rice please`. Then try **Increase** once on the two-dosa cart. | Show the egg exclusion and the rejected budget edit. Three D0020 units cost ₹858, over the request cap of ₹800. The quantity stays two. If a different dish fits the cap, use only the egg refusal. | M5 |
| 3:40–4:35 | Click **Review order** and pause. Read the items and total. Only if you want the simulation, click **Confirm order** once. | The preview is separate from purchase. The server checks a single-use approval and requires an extra approval strictly above ₹2,000. Show the returned receipt. | M2, M4, M5 |
| 4:35–5:15 | Click **Track order**. Open **Orders** and return to that receipt. | Show Placed, then Accepted after about 30 seconds from placement. Timestamps come from the simulator. There is no real driver. | M2, G3 |
| 5:15–6:00 | Switch to Inspector. Choose **Tools → search_restaurants → Edit as JSON**. Enter `{"dish_id":"D0001","sort":"distance"}` and click **Execute Tool**. Next execute `view_cart` with `{}`. | Show R001 and ₹343. The external client calls the same authenticated MCP service. Its evaluator identity has an independent cart. | M3, M1 |

## Two-minute fallback if Groq is unavailable

1. Acknowledge the failed request. Do not claim an AI success. If the database is healthy, open `/restaurant/R001` and use D0001 at ₹343. Use **Add** and show the cart. Clear any older contents first.
2. Click **Review order**. This route uses the existing deterministic preview flow through MCP. Show the actual response. Stop at the preview unless you choose to simulate checkout. If a write is uncertain, check Orders and Cart before any retry.
3. In the separate Inspector session, run `get_menu` with `{"restaurant_id":"R001","dish_id":"D0001"}`. Try `add_to_cart` with `{"dish_id":"D0010"}` to show the peanut exclusion. Never display private proof values.
4. If the database or API is unavailable, show [saved browser evidence](PHASE_5C_REPORT.md#browser-evidence) clearly labelled as an earlier run and end the live portion.
