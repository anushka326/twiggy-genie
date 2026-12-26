# Demo Video Script — Twiggy Genie (4-Minute Live Walkthrough)

**Status:** **Script prepared — video NOT yet recorded.**  
**Official video requirement check:** `PROBLEM_STATEMENT.md` in this workspace does **not** specify a mandatory video duration or file format. Check the AccioJob submission portal before recording in case an addendum specifies a time limit or upload format.  
**Target length:** ~4:00 (tight, judge-friendly, real live URLs).

## Pre-Recording Setup (Before Pressing Record)

1. Warm up Render **60 seconds early**: open `https://twiggy-genie-api-pt6w.onrender.com/ready` and confirm `{"status":"ready"}`.
2. Open Chrome at 100% zoom, incognito window, bookmarks bar hidden, DevTools **closed** (or Console open briefly only to show 0 errors).
3. Prepare a **synthetic demo member** (Pune, Shivajinagar `18.5308, 73.8475`, Vegetarian, Peanut excluded, ₹500 budget) — never show real email, passwords, JWTs, API keys, or personal GPS coordinates.
4. Keep **two tabs** ready:
   - Tab 1: `https://twiggy-genie-gules-phi.vercel.app`
   - Tab 2: `https://twiggy-genie-gules-phi.vercel.app/mcp` (and optionally MCP Inspector open on the **Tools** list only — hide auth headers!)
5. Ensure cart is empty and start on a fresh Genie conversation.

## Segment-by-Segment Script

| Timestamp | Page to Open | Screen Action | Sample Input / Prompt | Expected Visible Result | Voice-Over Script |
| --- | --- | --- | --- | --- | --- |
| **0:00–0:20** | Landing (`/`) | Scroll briefly past hero & headline | — | Brand, `"Your cravings. Your rules. One conversation."`, dish photo | *"Hi, I'm Anushka Pise. This is Twiggy Genie, built for AccioJob India AI Open 2026 Round 2 — ordering food safely from any AI assistant over MCP, or through our own web chat."* |
| **0:20–0:40** | Landing → Sign in → Preferences (`/profile`) | Show saved city, pin, diet, allergen, budget | — | Pune, Vegetarian, Peanut excluded, ₹500 budget, Delivery pin review box | *"The problem with AI food ordering is safety: an assistant shouldn't violate your allergies, exceed your budget, or place an order without asking. Twiggy Genie enforces all of these in backend code and PostgreSQL transactions — never just in prompts."* |
| **0:40–1:10** | Discover (`/discover?sort=distance`) | Point to nearest-first venues & open `Dosa Point 35` menu | — | `Dosa Point 35 · 79 m away · From 11 min`, restaurant & dish images | *"The catalogue has the 120 official restaurants and 3,000 dishes across six cities. Straight-line distances and simulated ETAs are computed server-side from the saved pin. Closed restaurants are blocked from ordering."* |
| **1:10–1:45** | Genie (`/chat`) | Send English discovery query; expand **MCP call** trace | `Suggest something vegetarian and spicy under ₹300 near me.` | Real Groq response, `1 MCP call search_restaurants`, 3 veg non-peanut dishes under ₹300 | *"In Genie chat, Groq calls the real authenticated Streamable HTTP MCP server. Every suggestion comes from live catalogue records — you can expand the trace to inspect the tool name, arguments, and timing."* |
| **1:45–2:15** | Genie (`/chat`) *(only if live Hinglish verified after Phase 8 redeploy)* | Send Hinglish request | `Koi spicy veg dish ₹250 ke andar dikhao.` | Matching spicy veg dishes ≤ ₹250, no peanut, Hinglish reply | *"It also understands Hinglish. Here it normalizes ₹250 ke andar and filters deterministically for spicy vegetarian dishes under ₹250 without bypassing any profile restriction."* |
| **2:15–2:45** | Menu (`/restaurant/R035`) → Cart → Genie | Click **Add** on `D0851` (`Veg Hakka Noodles`, ₹272), return to Genie | — | `Cart · 1` shared across Discover and Genie; ₹228 budget remaining | *"The manual UI and AI agent share one PostgreSQL cart. Adding Veg Hakka Noodles on the menu updates Genie's cart immediately."* |
| **2:45–3:15** | Genie (`/chat`) | Click **Review order**, pause 3 seconds, then click **Confirm order** | — | `1 MCP call preview_order`, `"Demo payment — no real money will be deducted."`, then `place_order` → `Placed` | *"Checkout always requires a separate preview and explicit user confirmation — and orders strictly above ₹2,000 trigger a second confirmation challenge. This is a simulation: no real money is deducted and no real delivery occurs."* |
| **3:15–3:35** | Tracking & Orders (`/orders`) | Show live status pill (`Placed`), click **Track order**, show order history | — | Order-specific SSE tracking card, single receipt in `/orders` | *"Status updates stream over an order-specific SSE endpoint and are driven by a restart-safe PostgreSQL simulator through Placed, Accepted, Preparing, Out for delivery, and Delivered. Eligible orders can be cancelled before preparation."* |
| **3:35–4:00** | MCP Hub (`/mcp`) & Closing | Show `https://twiggy-genie-api-pt6w.onrender.com/mcp`, 8 tool names, briefly show architecture diagram from `README.md` | — | Live public MCP endpoint, 8 tools, clean closing | *"Any external assistant can connect to the same `/mcp` endpoint using a bearer token from `/api/eval/token`. Our backend passes 100% of hosted security checks, and our full internal 40-intent evaluation scored 34/40 (85%) with zero constraint violations. Thank you!"* |

## Backup Workflow (If Render Cold-Starts or Groq Rate-Limits During Recording)

1. **Render cold start (~50–60 s):** Wait for `GET /ready` to return `{"status":"ready"}` *before* pressing record. If it sleeps mid-take, pause recording, hit `/ready`, and resume.
2. **Groq rate limit / cooldown:** Explain honestly that free-tier Groq rate limits apply; demonstrate deterministic ordering from `/restaurant/R035` → **Add** → **Review order** → **Confirm order** (works with **0** Groq calls through real MCP!).
3. **External client backup:** Keep sanitized screenshots from `frontend/.screens/phase-7a/` and `docs/PHASE_8_FINAL_REPORT.md` ready to narrate (clearly labeled as recorded runs).
