# A six-minute Twiggy Genie demonstration

Use the development database and a synthetic member. Purchases are simulated. Keep developer consoles, tokens and personal details off screen. This is a rehearsal, independent of the official evaluation.

## Set up before the clock starts

- Follow [the startup steps](PHASE_6B_REPORT.md#powershell-reproduction). Confirm `/ready` returns `ready`. Open Chrome at 100% zoom. Sign up in advance using **B** from the [manual guide](MANUAL_TESTING_GUIDE.md#profile-key). Save Bengaluru, test pin 12.97160 and 77.59460, vegetarian, peanut and egg excluded, budget ₹3,500. Use a fresh member with memory enabled and no prior receipts. Check speech permissions in advance. Clear the cart, start a new conversation and log out.
- Open Inspector using [section I](MANUAL_TESTING_GUIDE.md#i-external-mcp-with-inspector) a few minutes before the demo. Connect and check eight tools. The separate evaluator has a ₹500 budget and a city estimate. Keep Inspector on **Tools**. Do not show connection settings, raw IDs or authentication headers.
- This sequence combines separate tested workflows. Rehearse it on the demo device. Microphone capture and playback need a real device check. If Groq slows down, show the trace or use the fallback below.

| Time | Page and action | What to show and say | Coverage |
| --- | --- | --- | --- |
| 0:00–0:35 | Open http://localhost:5173/login and sign in privately. Click **Preferences**. | Point to the diet, exclusions and budget. The selected city and delivery coordinates drive eligibility and estimates. | M1 |
| 0:35–1:15 | Open **Discover** and search Chaat Hub 1. Then click **Genie → New conversation**. | Compare venue and dish photos. Show the current meal question and speech language setting. | M2, time |
| 1:15–2:00 | On a tested device dictate, correct and explicitly send `Find a vegetarian dosa under ₹800 within 45 minutes at Chaat Hub 1`. Open **MCP call** beneath the response. | Show the real `search_restaurants` arguments, timing and result. Read the actual dish ID, tags, image, price and ETA. The verified example was D0020 Masala Dosa at ₹286. A different qualifying dosa is possible. If input is unavailable type it and try Speak response. Disclose any unavailable audio. | M3, M4, G1 |
| 2:00–2:45 | Click the recommendation’s **Add** button. Wait for one line. Send `Quantity do kar do.`, then `Cart mein kya hai?`. | Expand the trace showing `view_cart` and `add_to_cart`. Show the website cart matching the conversation. D0020 totals ₹572 for two. | M2, M4, Hinglish |
| 2:45–3:20 | Send `Egg fried rice please`. Then try **Increase** once on the two-dosa cart. | Show the egg exclusion and the rejected budget edit. Three D0020 units cost ₹858, over the request cap of ₹800. The quantity stays two. If a different dish fits the cap, use only the egg refusal. | M5 |
| 3:20–4:05 | Click **Review order** and pause. Read the items and total. Only if you want the simulation, click **Confirm order** once. | The preview is separate from purchase. The server checks a single-use approval and requires an extra approval strictly above ₹2,000. Show the returned receipt. | M2, M4, M5 |
| 4:05–4:45 | Watch the live card in chat and click **Track order**. | Show Placed and Accepted after about 30 seconds. Confirm the single receipt in Orders. | M2, G3 |
| 4:45–5:25 | Visit **Preferences → Genie Memory**. Return to Genie, start a new conversation and send `Order my usual.` | Identify the just-placed dish. Show a new MCP check and preview. Cancel checkout without placing another order. | G2, M5 |
| 5:25–6:00 | Switch to the authenticated Inspector tools list and [evaluation table](../README.md#evaluation-results). | Show eight tools, 34/40 in the historical run, unresolved cases and 48/48 separate MCP checks. Explain the targeted recovery without recalculating the full score. | M3, M6 |

## Two-minute fallback if Groq is unavailable

1. Acknowledge the failed request. Do not claim an AI success. If the database is healthy, open `/restaurant/R001` and use D0001 at ₹343. Use **Add** and show the cart. Clear any older contents first.
2. Click **Review order**. This route uses the existing deterministic preview flow through MCP. Show the actual response. Stop at the preview unless you choose to simulate checkout. If a write is uncertain, check Orders and Cart before any retry.
3. In the separate Inspector session, run `get_menu` with `{"restaurant_id":"R001","dish_id":"D0001"}`. Try `add_to_cart` with `{"dish_id":"D0010"}` to show the peanut exclusion. Never display private proof values.
4. If the database or API is unavailable, show [saved browser evidence](PHASE_5C_REPORT.md#browser-evidence) clearly labelled as an earlier run and end the live portion.
