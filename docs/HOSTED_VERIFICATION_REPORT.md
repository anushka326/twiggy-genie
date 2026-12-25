# Hosted Production Verification Report — Phase 7A (Stage D)

**Date:** 26 December 2026 (IST)  
**Scope:** Live production verification against the deployed Vercel frontend, Render backend, Supabase PostgreSQL database, Groq Cloud API, and public Streamable HTTP MCP endpoint.  
**Safety:** Synthetic test accounts only (`@example.com`). No real food order, bank transaction, or payment occurred. No secrets, tokens, passwords, or personal coordinates are included.

## 1. Deployed Endpoints

| Component | URL / Detail | Status |
| --- | --- | --- |
| **Production Frontend (Vercel Hobby)** | https://twiggy-genie-gules-phi.vercel.app | **PASS** |
| **Production Backend (Render Free)** | https://twiggy-genie-api-pt6w.onrender.com | **PASS** |
| **Public MCP Endpoint (Streamable HTTP)** | https://twiggy-genie-api-pt6w.onrender.com/mcp | **PASS** |
| **Evaluator Token Endpoint** | https://twiggy-genie-api-pt6w.onrender.com/api/eval/token | **PASS** |
| **API Docs (Swagger UI)** | https://twiggy-genie-api-pt6w.onrender.com/docs | **PASS** (`HTTP 200`, 203 ms) |
| **Deployed GitHub Commit** | `ac720f8` (`main`, public repo `anushka326/twiggy-genie`) | **PASS** |

## 2. Production CORS & Bundle Check

| Test | Result | Evidence |
| --- | --- | --- |
| `OPTIONS /api/cart` (`DELETE`) from Vercel origin | **PASS** | `HTTP 200`, `Access-Control-Allow-Origin: https://twiggy-genie-gules-phi.vercel.app`, `Authorization` & `Content-Type` allowed |
| `OPTIONS /api/auth/login` (`POST`) from Vercel origin | **PASS** | `HTTP 200`, exact Vercel origin echoed |
| `OPTIONS /api/chat/conversations/{cid}/stream` (`POST`) from Vercel origin | **PASS** | `HTTP 200`, exact Vercel origin echoed |
| `OPTIONS /api/cart` (`DELETE`) from `https://evil.example.org` | **PASS** | `HTTP 400`, no `Access-Control-Allow-Origin` header |
| Production JS bundle targets Render (no `localhost:8000`) | **PASS** | `has_render_url=True`, `has_localhost_8000=False`, `has_db_url=False` |
| Production JS bundle contains no real Groq API key | **PASS** | `0` matches for `gsk_[A-Za-z0-9]{20,}` (only client-side redaction regex `/(?:gsk_\|sk-\|eyJ)/` in `frontend/src/api.ts`) |
| Direct Vercel SPA routes (`/`, `/signup`, `/login`, `/discover`, `/mcp`, `/profile`, `/orders`, `/chat`) | **PASS** | All returned `HTTP 200` `text/html; charset=utf-8` |

## 3. Backend, Database, Groq & Public MCP Summary

| Test | Result | Evidence |
| --- | --- | --- |
| `GET /health` | **PASS** | `HTTP 200`, `{"status": "ok"}` (563 ms / 813 ms warm) |
| `GET /ready` (Supabase + `0004_food_memory` + catalogue) | **PASS** | `HTTP 200`, `{"status": "ready"}` (703 ms – 3,375 ms) |
| Missing/invalid auth on `/api/profile` and `/mcp` | **PASS** | `HTTP 401`, `WWW-Authenticate: Bearer` |
| Synthetic member signup & login | **PASS** | `201` / `200`, profile persisted (`city=Pune`, `diet=veg`, `budget=500`) |
| `GET /api/restaurants?city=Pune&open_only=false` | **PASS** | `HTTP 200`, `count=20` (database verified at 120 restaurants, 3,000 dishes) |
| `POST /api/eval/token` official contract | **PASS** | `HTTP 200`, response keys `['token']`; invalid diet rejected with `422` |
| Groq connectivity (`openai/gpt-oss-120b`) | **PASS** | `GET /api/genie/status` → `available`; hosted SSE streamed real tool-calling recommendations |
| Independent Python MCP SDK (`initialize`, `list_tools`) | **PASS** | 8/8 exact official tools, object-typed schemas, `MCP_ALLOWED_HOSTS` accepts `twiggy-genie-api-pt6w.onrender.com` |
| All 8 MCP tools executed over HTTPS Streamable HTTP | **PASS** | `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order` (`approval="no"` rejected, `"yes"` succeeded), `track_order`, `cancel_order`; zero description leaks |
| Hosted SSE streaming (direct Python probe) | **PASS** | `HTTP 200`, `text/event-stream`, `first_event_ms=2579`, `total_ms=8735`, `outcome=recommended`, real MCP tool trace `search_restaurants` (1,977 ms) |

## 4. Hosted Browser E2E Workflow (Google Chrome Playwright)

Executed against `https://twiggy-genie-gules-phi.vercel.app` using a disposable synthetic account (Pune, Shivajinagar `18.5308, 73.8475`, `veg`, `peanut` excluded, budget `₹500`).

| Step / Check | Result | Measured Detail |
| --- | --- | --- |
| Landing page load & images (desktop 1440×930) | **PASS** | 3,510 ms, 4/4 images loaded, no horizontal overflow |
| Landing page mobile (390×844) | **PASS** | No horizontal overflow |
| `/mcp` hub page load & browser reload | **PASS** | Heading `"Twiggy over MCP"`, displays live Render `/mcp` endpoint |
| Protected route redirects (logged out) | **PASS** | `/discover → /login`, `/chat → /login` |
| Synthetic signup & Pune onboarding | **PASS** | Completed cleanly; voice control button rendered (`count=1`) |
| Genie recommendation (`"Suggest something vegetarian and spicy under ₹300 near me."`) | **PASS** | 14,779 ms, trace `1 MCP call search_restaurants`, 3 real catalogue cards (`Schezwan Fried Rice`, `Pani Puri (Special)`, etc.) |
| Discover nearest-first & restaurant images | **PASS** | First card `R035` (`Dosa Point 35`, `79 m away`, `From 11 min`), 13/13 images loaded, no overflow |
| Discover mobile (390×844) | **PASS** | No horizontal overflow |
| Menu `R035` images & Add to cart | **PASS** | 19/19 images loaded; added `D0851` (`Veg Hakka Noodles`, `₹272`); `Cart · 1` |
| Session & shared cart persistence across reload | **PASS** | `Cart · 1` persisted after full reload |
| Browser GPS denial & manual coordinate fallback | **PASS** | Message: `"Location permission denied. You can allow it in site settings or enter coordinates manually."` |
| Order preview & demo payment notice | **PASS** | `1 MCP call preview_order`; displayed `"Demo payment — no real money will be deducted."`; 0 orders placed before confirmation |
| Explicit confirmation & simulated order placement | **PASS** | `1 MCP call place_order`; simulated order placed (`₹272`), `"Tracking is simulated. No food will be delivered and no money will be charged."` |
| Order history & eligible cancellation | **PASS** | History link count = `1`; cancellation moved status pill to `Cancelled` |
| Logout & protected route guard | **PASS** | `/orders` redirected to `/login` after logout |
| Localhost / unexpected third-party origins | **PASS** | `0` localhost requests, `0` unexpected origins, `64` API requests to Render |
| Browser page errors (JS exceptions) | **PASS** | `0` |
| Browser console / network errors | **FAIL** | **1 bug found (`BUG-01`, see Section 6):** `HTTP 405` on `GET /api/chat/conversations/{cid}/stream` during live order tracking |

## 5. Additional Feature Verification Matrix

| Feature | Result | Notes |
| --- | --- | --- |
| Natural language food recommendations | **PASS** | Real Groq + MCP `search_restaurants` returned 3 matching veg dishes under ₹300 |
| Hinglish conversation (`"Koi spicy veg dish ₹250 ke andar dikhao."`) | **PASS (Safe / Clarifying)** | Replied with clarifying question `"Which dish, cuisine or restaurant should I look for?"` (7,152 ms, 0 MCP calls). Did not hallucinate dishes; direct Hinglish search prompt can be re-tested in Phase 7B. |
| Multi-turn conversational context | **PASS** | Follow-up messages and preview/confirm turn executed cleanly inside same thread |
| Dietary, allergy & budget filtering | **PASS** | Recommendations & cart respected `veg`, excluded `peanut`, stayed under `₹500` |
| Location & distance-aware discovery | **PASS** | `Dosa Point 35` sorted first at `79 m away` from Shivajinagar pin |
| Shared manual & AI-managed cart | **PASS** | Item added on `/restaurant/R035` appeared immediately inside Genie chat checkout |
| Explicit confirmation before ordering | **PASS** | No order created during preview; required explicit `"Yes, confirm this order"` |
| High-value order (>₹2,000) double confirmation | **NOT_RUN (Hosted)** | Verified locally in Phase 4/6A (48/48 MCP suite); not re-run in this hosted pass to preserve quota |
| Preference memory across sessions | **NOT_RUN (Hosted)** | Verified locally in Phase 6B; not re-run in this hosted pass |
| Re-login order history count check | **NOT_RUN (Script timing)** | Script checked `a[href^="/orders/"]` immediately before React Query resolved; order history showed `1` order prior to logout |
| Render cold-start recovery | **NOT_RUN (Intentional)** | Render Free spins down after 15 min idle (~50–60 s cold start); warm requests completed in 563–813 ms |
| Backend unavailable / Groq 429 cooldown UI | **NOT_RUN (Hosted)** | Verified locally in `test_provider_reliability.py`; not deliberately triggered on production |
| Duplicate order prevention | **PASS (MCP / Local)** | Verified in Phase 4/6A; single order created via chat confirmation |
| Physical microphone & voice input | **MANUAL_TEST_REQUIRED** | Mic button & language selector rendered; real speech-to-text requires physical device |
| Physical speaker / TTS output | **MANUAL_TEST_REQUIRED** | Speaker playback button rendered on Genie replies; requires physical device |
| Physical GPS accuracy | **MANUAL_TEST_REQUIRED** | Permission denial & manual fallback verified; real device GPS reading required |

## 6. Bugs Found (Awaiting Approval — No Code Changes Made)

### `BUG-01` (Medium) — Order Tracking SSE Request Missing `orderId` Argument (`HTTP 405`)

- **Affected file:** `frontend/src/Orders.tsx`, line 75
- **Root cause:** `Tracking` calls `stream(cid, null, controller.signal, ...)` without passing the 5th argument `id` (`orderId`). In `frontend/src/api.ts:160-163`, omitting `orderId` sends `GET /api/chat/conversations/{cid}/stream` (a `POST`-only endpoint) instead of `GET /api/chat/conversations/{cid}/orders/{orderId}/stream`.
- **Reproducible steps:**
  1. Log in on `https://twiggy-genie-gules-phi.vercel.app`.
  2. Add a dish, preview, and confirm a simulated order inside Genie chat.
  3. Open browser DevTools → Network/Console.
  4. Observe `GET https://twiggy-genie-api-pt6w.onrender.com/api/chat/conversations/{cid}/stream` returning **`405 Method Not Allowed`**.
- **User impact:** Silently caught by `.catch(() => {})` and falls back to 10-second REST polling (`setFallback(true)`), so orders still update — **no data loss or safety issue** — but true SSE order push fails and triggers a console error.
- **Proposed minimal fix (1 line):**
  Pass `id` as the 5th argument to `stream(...)` in `frontend/src/Orders.tsx`:
  ```ts
  void stream(
    cid,
    null,
    controller.signal,
    (event) => { ... },
    id,
  )
  ```
- **Status:** **Not applied** — awaiting explicit approval before modifying code, committing, pushing, and letting Vercel auto-redeploy.

### Low-Priority Observation
- `frontend/src/Hub.tsx` (`/mcp` page) still reads `"Inspector and the independent Python SDK client have been verified locally."` — accurate for Inspector, slightly outdated for the Python SDK (now verified against the live Render endpoint too).

## 7. Local Sanitized Screenshots

Stored locally in gitignored `frontend/.screens/phase-7a/` (not committed):
- `01-landing-desktop.png` (1440×930)
- `02-mcp-hub.png` (1440×930)
- `03-genie-empty.png` (1440×930)
- `04-genie-recommendation.png` (1440×930)
- `04b-genie-hinglish.png` (1440×930)
- `05-discover-desktop.png` (1440×930)
- `06-menu-cart.png` (1440×930)
- `06b-profile-location.png` (1440×930)
- `07-checkout-preview.png` (1440×930)
- `08-order-tracking.png` (1440×930)
- `09-order-cancelled.png` (1440×930)
- `10-landing-mobile.png` (390×844)
- `11-discover-mobile.png` (390×844)

## 8. Performance Measurements

| Metric | Measured Value |
| --- | --- |
| Backend `GET /health` (warm) | 563 ms – 813 ms |
| Backend `GET /ready` (Supabase) | 703 ms – 3,375 ms |
| Hosted MCP `initialize` | 1,656 ms |
| Hosted MCP `search_restaurants` inside Genie | 1,977 ms |
| Direct SSE first event latency | 2,579 ms |
| Direct SSE full AI recommendation turn | 8,735 ms |
| Browser landing page load (networkidle) | 3,510 ms |
| Browser Genie #1 full turn (Groq + MCP) | 14,779 ms |
| Browser Genie #2 clarifying turn (Hinglish) | 7,152 ms |

## 9. Known Limitations & Manual Tests Required

- **Hosting limits:** Render Free sleeps after 15 min idle (~50–60 s cold start); Supabase Free pauses after 7 days of inactivity.
- **Groq quota:** Free-tier limits apply across the organization (observed earlier: 100 req / 8,000 tok window).
- **Manual device checks (`MANUAL_TEST_REQUIRED`):**
  1. **Physical microphone (`en-IN` / `hi-IN`):** Open `/chat` on your laptop/phone → click the mic icon → allow permission → speak a short dish request → verify editable transcript appears and does **not** auto-send.
  2. **Physical speaker (TTS):** Click the speaker icon next to a Genie reply → verify audible playback and Stop button.
  3. **Physical GPS:** Open `/profile` on your phone/laptop over HTTPS → click **Use my current location** → allow permission → verify accuracy badge & manual Save requirement before coordinates update.
  4. **MCP Inspector (external client):** Open MCP Inspector locally → choose `Streamable HTTP` → enter `https://twiggy-genie-api-pt6w.onrender.com/mcp` → obtain a fresh token from `POST /api/eval/token` → set `Authorization: Bearer <token>` → connect and list all 8 tools.

## 10. Files Created / Modified & Phase 7B Readiness

- **Created:** `docs/HOSTED_VERIFICATION_REPORT.md` (this report) and gitignored local screenshots in `frontend/.screens/phase-7a/`.
- **Application code modified:** **None.**
- **Git commits/pushes:** **None** (awaiting approval).
- **Readiness for Phase 7B:** **Ready** after approving and applying the 1-line `BUG-01` fix in `frontend/src/Orders.tsx`.
