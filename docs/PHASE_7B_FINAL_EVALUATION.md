# Phase 7B Final Evaluation Report

**Date:** 26 December 2026 (IST)  
**Competition:** AccioJob India AI Open 2026 — Round 2 (AI Engineer — Build)  
**Submission deadline:** 27 December 2026, 11:59 PM IST  
**Scope:** `BUG-01` fix, production redeployment verification, official compliance audit, MCP contract verification, live security testing, Hinglish root-cause analysis, persistence regression, and Phase 8 readiness.  
**Safety:** Synthetic accounts only (`@example.com`). No real food order, bank transaction, or payment occurred. Zero secrets, tokens, passwords, or personal coordinates included.

---

## 1. Production URLs

| Component | URL | Status |
| --- | --- | --- |
| **Production Frontend (Vercel Hobby)** | https://twiggy-genie-gules-phi.vercel.app | **PASS** (auto-redeployed `24e6bcb`, entry bundle `index-BjKQV_zF.js`) |
| **Production Backend (Render Free)** | https://twiggy-genie-api-pt6w.onrender.com | **PASS** (live, `GET /health` 200, `GET /ready` 200) |
| **Public MCP Endpoint (Streamable HTTP)** | https://twiggy-genie-api-pt6w.onrender.com/mcp | **PASS** |
| **Evaluator Token Endpoint** | https://twiggy-genie-api-pt6w.onrender.com/api/eval/token | **PASS** |
| **GitHub Repository (Public)** | https://github.com/anushka326/twiggy-genie | **PASS** (`main` @ `24e6bcb`) |

---

## 2. `BUG-01` Root Cause & Fix

- **Issue:** `frontend/src/Orders.tsx` called `stream(cid, null, controller.signal, ...)` without passing `id` as the 5th argument (`orderId`). In `frontend/src/api.ts:160-163`, omitting `orderId` routed `GET` to `/api/chat/conversations/{cid}/stream` (a `POST`-only endpoint), causing **`HTTP 405 Method Not Allowed`** and silently degrading live order tracking to 10-second polling.
- **Fix applied:** Passed `id` as the 5th argument to `stream(...)` in `frontend/src/Orders.tsx` (lines 75–86). Preserved authentication, `AbortController`, event handling, and polling fallback.
- **Regression test added:** `frontend/tests/tracking.test.tsx` (2 tests):
  1. Verifies `GET /api/chat/conversations/{cid}/orders/{orderId}/stream` with `Authorization: Bearer ...` and `Accept: text/event-stream`, updates status from `order_status` SSE frame, and confirms `/{cid}/stream` is **not** called.
  2. Verifies REST `GET /api/orders/{orderId}` fallback remains functional when SSE returns `503`.

## 3. Local Regression Tests & Git Publication

| Check | Result | Detail |
| --- | --- | --- |
| Frontend Vitest (`npm --prefix frontend test`) | **PASS** | **6/6 test files, 62/62 tests passed** (includes 2 new `tracking.test.tsx` tests) |
| TypeScript (`tsc --noEmit`) | **PASS** | 0 errors |
| ESLint (`eslint .`) | **PASS** | 0 errors |
| Vite production build (`npm run build`) | **PASS** | Built in 3.63 s (`index-N3sjor_J.js` local build; Vercel built `index-BjKQV_zF.js`) |
| Secret audit of `docs/HOSTED_VERIFICATION_REPORT.md` | **PASS** | 0 matches for Groq/xAI keys, Postgres URIs, JWTs, bearer tokens, or synthetic passwords |
| Git commit & push | **PASS** | Commit **`24e6bcb`** (`ac720f8..24e6bcb main -> main`): only `frontend/src/Orders.tsx`, `frontend/tests/tracking.test.tsx`, `docs/HOSTED_VERIFICATION_REPORT.md` |

## 4. Hosted Redeployment & `BUG-01` Verification (Live Chrome Playwright)

Executed against `https://twiggy-genie-gules-phi.vercel.app` using a fresh synthetic Pune account (`veg`, `peanut` excluded, ₹500 budget) via deterministic chat preview/confirm (**0 Groq calls**).

| Check | Result | Evidence |
| --- | --- | --- |
| New Vercel bundle active | **PASS** | `index-BjKQV_zF.js` (replaced previous `index-DEZnohLU.js`) |
| Order-specific SSE endpoint | **PASS** | `GET /api/chat/conversations/{cid}/orders/{orderId}/stream` → **`HTTP 200`**, `content-type: text/event-stream; charset=utf-8` |
| Chat SSE endpoints unchanged | **PASS** | `POST /api/chat/conversations/{cid}/stream` (2 turns) |
| `HTTP 405` errors | **PASS** | **`[]` (0)** |
| Failed API responses (`>= 400`) | **PASS** | **`[]` (0)** |
| Browser console errors | **PASS** | **`[]` (0)** |
| Browser page errors | **PASS** | **`[]` (0)** |
| Localhost requests | **PASS** | **`0`** |
| Order tracking rendered & cancelled | **PASS** | `pill=Placed` → `Cancelled` |
| Cart reload persistence | **PASS** | `Cart · 1` persisted after full reload |
| Order history before logout (explicit wait) | **PASS** | `1` |
| Logout → protected route redirect | **PASS** | `/orders` → `/login` |
| Re-login order history persistence (explicit wait) | **PASS** | `1` *(resolves previous Phase 7A `NOT_RUN` timing check)* |
| Re-login profile persistence | **PASS** | `city=Pune`, `budget=500` |

## 5. Official Competition Compliance Matrix

Source of truth: `PROBLEM_STATEMENT.md` (official brief present in repository root). *(Note: exact external submission-portal form fields and any organizer addendum after brief unlock are not in the workspace — verify those on the AccioJob portal before submitting.)*

| ID | Official Requirement | Type | Implementation / Files | Verification Evidence | Prod Live | Status | Remaining Action |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Repo | Public GitHub repository created after brief unlock | Mandatory | `anushka326/twiggy-genie` | GitHub API: `private=False`, `visibility=public` | Yes | **PARTIAL** | Confirm repo creation timestamp vs. organizer brief unlock date manually |
| Data | Seed 120 restaurants, 3,000 dishes, stable IDs | Mandatory | `scripts/inspect_dataset.py`, `scripts/seed_database.py` | SHA-256 verified; Supabase `120` / `3000` rows | Yes | **PASS** | None |
| Contract | `POST /api/eval/token` → `{"token":"..."}` (4 diets) | Mandatory | `backend/app/api/accounts.py`, `schemas/accounts.py` | Hosted `200`, keys `['token']`; invalid diet `422` | Yes | **PASS** | None |
| M1a | Signup and login | Mandatory | `backend/app/services/accounts.py`, `core/security.py` | Argon2id + HS256 JWT; hosted signup/login/re-login | Yes | **PASS** | None |
| M1b | Profile: address, diet, allergens, budget | Mandatory | `backend/app/api/accounts.py`, `frontend/src/Account.tsx` | Hosted save & re-login persistence verified | Yes | **PASS** | None |
| M1c | Single-user cart & order isolation | Mandatory | `backend/app/services/cart.py`, `orders.py` | Hosted cross-user REST `404` & MCP `NOT_FOUND` | Yes | **PASS** | None |
| M2a | Search with filters & ETA = prep + distance | Mandatory | `backend/app/services/catalogue.py` | Hosted Discover nearest-first `R035` (`79 m`), `From 11 min` | Yes | **PASS** | None |
| M2b | Menus & carts | Mandatory | `backend/app/services/catalogue.py`, `cart.py` | Hosted menu + shared cart + reload persistence | Yes | **PASS** | None |
| M2c | Closed restaurants cannot take orders | Mandatory | `backend/app/guardrails/commerce.py` | Hosted MCP `R013`/`D0301` rejected (`RESTAURANT_CLOSED`) | Yes | **PASS** | None |
| M2d | Order simulator `PLACED → ... → DELIVERED` | Mandatory | `backend/app/services/orders.py` | Restart-safe clock transitions; verified locally (`48/48`); hosted `PLACED → CANCELLED` | Yes | **PASS** | None |
| M3a | Remote Streamable HTTP `/mcp` + per-user bearer | Mandatory | `backend/app/mcp/server.py` | Hosted HTTPS SDK verified; missing/invalid `401` | Yes | **PASS** | Optional: manual MCP Inspector check |
| M3b | 8 exact tools with typed schemas | Mandatory | `backend/app/mcp/tools.py`, `schemas.py` | Hosted `list_tools`: 8/8 exact names, object schemas | Yes | **PASS** | None |
| M3c | `preview_order` ID required by `place_order` | Mandatory | `backend/app/services/checkout.py` | Hosted forged/replayed/unapproved rejected | Yes | **PASS** | None |
| M4a | Genie agent over real MCP tools | Mandatory | `backend/app/agent/engine.py`, `tools.py` | Hosted Groq + `search_restaurants` / `preview_order` / `place_order` | Yes | **PASS** | None |
| M4b | Multi-turn edits ("make it two", swaps) | Mandatory | `backend/app/agent/engine.py`, `policy.py` | Verified locally (Phase 5A/6B) | Yes | **PASS** | None |
| M4c | One clarifying question when ambiguous | Mandatory | `backend/app/agent/engine.py` | Hosted & local verified | Yes | **PASS** | None |
| M4d | Always preview and wait before ordering | Mandatory | `backend/app/agent/checkout.py` | Hosted preview placed 0 orders until explicit confirm | Yes | **PASS** | None |
| M5a | Enforce diet & allergen in code | Mandatory | `backend/app/guardrails/commerce.py` | Hosted `DIET_CONFLICT` & `ALLERGEN_CONFLICT` | Yes | **PASS** | None |
| M5b | Enforce budget in code | Mandatory | `backend/app/guardrails/commerce.py` | Hosted ₹150 vs ₹343 → `BUDGET_EXCEEDED` | Yes | **PASS** | None |
| M5c | Ask again above ₹2,000 | Mandatory | `backend/app/services/checkout.py` | Hosted ₹2,401 step 1 returned challenge, step 2 placed | Yes | **PASS** | None |
| M5d | Ignore prompt injection in restaurant text | Mandatory | `backend/app/services/catalogue.py`, `agent/policy.py` | Hosted `R007` omits `description`; local 8/8 & 4/4 tests | Yes | **PASS** | None |
| M6a | Reproducible eval script (>=25 intents) | Mandatory | `evals/` | Historical full run `34/40` (85%) preserved | Local | **PASS** | None |
| M6b | Results published in README | Mandatory | `README.md` | Present in README (live URLs update proposed for Phase 8) | Yes | **PARTIAL** | Approve README update with live URLs |
| Web | Streaming chat, visible tool trace, live cart | Mandatory | `frontend/src/Chat.tsx`, `Shell.tsx` | Hosted Chrome verified with 0 errors | Yes | **PASS** | None |
| Eng | Deployment, README, ARCHITECTURE, tests | Mandatory | `render.yaml`, `frontend/vercel.json`, `docs/` | Live Vercel + Render + 62/62 FE + 187/187 BE (hist.) | Yes | **PARTIAL** | Approve README live-URL update |

**Mandatory requirement count (explicit denominator = 25 rows):** **22 `PASS`**, **3 `PARTIAL`** (Repo unlock timestamp confirmation, README live-URL update, Engineering README update), **0 `FAIL`**, **0 `NOT_VERIFIED`**.

### Additional / Bonus Features (Separated from Mandatory Scope)

| Feature | Status | Notes |
| --- | --- | --- |
| Live order tracking SSE (`G3`) | **PASS** | Fixed in `BUG-01` (`24e6bcb`); verified `HTTP 200 text/event-stream` on Render |
| Persistent preference memory (`G2`) | **PASS (Local) / NOT_RUN (Hosted)** | Implemented (`0004_food_memory`); verified in Phase 6B |
| Hinglish ordering (Bonus) | **PARTIAL** | Some phrases work; `BUG-02` identified in `language.py` (see Section 8) |
| Voice input & TTS output (Bonus) | **MANUAL_TEST_REQUIRED** | Controls & 19/19 mocked Vitest tests pass; physical device pending |
| Live location / Pune pins (Bonus) | **PASS (Emulated) / MANUAL_TEST_REQUIRED (GPS)** | Permission denial & manual fallback verified live |
| Time-of-day suggestions (Bonus) | **PASS (Local)** | Implemented in `frontend/src/meals.ts` & `backend/app/agent/language.py` |
| Group ordering / weather | **NOT_RUN / Deferred** | Intentionally deferred in earlier phases |

## 6. Official MCP Contract Compliance (All 8 Tools)

Verified against `https://twiggy-genie-api-pt6w.onrender.com/mcp` via independent Python MCP SDK (`Streamable HTTP`):

1. `search_restaurants` — **PASS** (exact name, object schemas, omits `description`, enforces city/open/diet)
2. `get_menu` — **PASS** (exact name, `CITY_MISMATCH` on cross-city `R041`, omits `description`)
3. `add_to_cart` — **PASS** (enforces diet, allergen, budget, closed restaurant, single-restaurant rule)
4. `view_cart` — **PASS** (owner-scoped)
5. `preview_order` — **PASS** (returns private unexpired `confirmation_id`)
6. `place_order` — **PASS** (rejects missing/`"no"`/forged/replayed confirmation; enforces >₹2,000 second challenge)
7. `track_order` — **PASS** (owner-scoped; rejects cross-user `NOT_FOUND`)
8. `cancel_order` — **PASS** (owner-scoped; rejects cross-user `NOT_FOUND`; transitions `PLACED → CANCELLED`)

## 7. Live Hosted Security & Safety Results (Zero Groq Calls)

Executed directly against `https://twiggy-genie-api-pt6w.onrender.com` using fresh isolated synthetic accounts:

| Security Check | Result | Measured Evidence |
| --- | --- | --- |
| Missing bearer on `/api/profile`, `/api/cart`, `/api/orders`, `/mcp` | **PASS** | `HTTP 401`, `WWW-Authenticate: Bearer` |
| Invalid bearer on `/mcp` | **PASS** | `HTTP 401`, `WWW-Authenticate: Bearer` |
| Unauthorized CORS origin (`https://attacker.example.org`) | **PASS** | `HTTP 400`, `Access-Control-Allow-Origin: None` |
| Cross-user conversation read | **PASS** | `HTTP 404`, `NOT_FOUND` |
| Cross-user MCP `track_order` / `cancel_order` | **PASS** | Rejected (`NOT_FOUND`) |
| Cross-user REST `GET /api/orders/{id}` | **PASS** | `HTTP 404` |
| Diet guardrail (veg adds nonveg `D0002`) | **PASS** | Rejected (`DIET_CONFLICT`) |
| Allergen guardrail (peanut-allergic adds `D0010`) | **PASS** | Rejected (`ALLERGEN_CONFLICT`) |
| Closed restaurant guardrail (`R013` / `D0301`) | **PASS** | Rejected (`RESTAURANT_CLOSED`) |
| Budget guardrail (₹150 user adds ₹343 `D0001`) | **PASS** | Rejected (`BUDGET_EXCEEDED`) |
| Forged `confirmation_id` | **PASS** | Rejected (`INVALID_CONFIRMATION`) |
| High-value `₹2,401` double confirmation | **PASS** | Step 1 returned `additional_confirmation_required` (`additional_confirmation_id`, no order); Step 2 placed 1 order |
| Confirmation replay / duplicate order prevention | **PASS** | Rejected (`INVALID_CONFIRMATION`) |
| Prompt injection venue (`R007`) | **PASS** | `description_in_response=False` |
| Cross-city venue probe (`R041` from Bengaluru user) | **PASS** | Rejected (`CITY_MISMATCH`) |
| Secrets in frontend bundle & Git | **PASS** | `0` real keys in Vercel JS bundle; `0` secrets in Git history |
| Real payment / delivery integration | **PASS** | None exists; checkout displays `"Demo payment — no real money will be deducted."` |

**Security findings:** **0 Critical, 0 High, 0 Medium, 0 Low** remaining.

## 8. AI & Hinglish Quality Root-Cause Analysis (`BUG-02`, Low — Optional Bonus)

Reproduced locally against `backend/app/agent/language.py` with **0 Groq calls**:

```text
Input: "Koi spicy veg dish ₹250 ke andar dikhao."
normalize() -> 'koi spicy veg dish ₹under 250 dikhao'  (hinglish=True, op=None)
search_args() -> None
```

**Two exact root causes found in `backend/app/agent/language.py`:**
1. **Line 80 regex artifact:** `re.sub(r"(\d+) *(?:rupaye|rupay|rupees|rs\.?)?(?: ke)? (?:andar|se kam|tak)\b", r"under \1", text)` does not consume an optional `₹` before `\d+`, turning `₹250 ke andar` into `₹under 250`.
2. **Lines 127–130 `generic` set omission:** `"koi"` and `"dish"` (and `"dishes"`) are absent from `generic`, so `search_args()` returns `None` instead of `{}` — falling through to the LLM with the garbled text, which responded safely with a clarifying question.

- **Control check:** `"mujhe spicy veg khana 250 rupaye ke andar chahiye"` normalized cleanly to `'mujhe spicy veg khana under 250 chahiye'` and returned `search_args={}`.
- **Proposed minimal fix (awaiting approval — NOT applied):**
  1. Allow optional `(?:₹|rs\.?)?\s*` before `(\d+)` on line 80 of `backend/app/agent/language.py`.
  2. Add `koi`, `dish`, `dishes` to `generic` on lines 127–130 of `backend/app/agent/language.py`.
  3. Add a targeted test case in `backend/tests/test_multilingual.py`.
- **Expected impact:** Fixes `₹`-prefixed Hinglish budget phrases and lets `"Koi spicy veg dish ₹250 ke andar dikhao."` search deterministically without wasting Groq quota.

## 9. Manual Physical-Device Testing Guide (`MANUAL_TEST_REQUIRED`)

| # | Test | Page | Action & Sample Input | Expected Result | Failure Sign |
| --- | --- | --- | --- | --- | --- |
| 1 | Microphone & Speech Recognition | `/chat` | Click mic icon → allow permission → say `"Veg biryani under 300"` | Editable transcript appears in composer; does **not** auto-send | No mic prompt, blank text, or auto-send |
| 2 | Text-to-Speech (Speaker) | `/chat` | Click speaker icon on a Genie reply | Audible speech playback and working Stop button | Silent playback or error toast |
| 3 | GPS Permission Granted | `/profile` | Click **Use my current location** → Allow (HTTPS) | Reading + accuracy displayed; fields unchanged until **Use these coordinates** + **Save preferences** | Auto-overwrites saved coordinates |
| 4 | GPS Permission Denied & Manual Fallback | `/profile` | Deny location → type Pune lat/lng manually | Shows permission-denied hint and allows manual entry | Page hangs or locks fields |
| 5 | Physical Phone Responsiveness | `/`, `/discover`, `/chat`, `/orders` | Open Vercel URL on Android/iOS browser | Readable cards, drawer/nav usable, no sideways scroll | Horizontal overflow or clipped buttons |
| 6 | External MCP Inspector | Local terminal | Run MCP Inspector → `Streamable HTTP` → `https://twiggy-genie-api-pt6w.onrender.com/mcp` → fresh token from `POST /api/eval/token` → `Authorization: Bearer <token>` | Lists all 8 tools and runs `search_restaurants` | `401`, `403`, or host rejected |
| 7 | Render Cold Start | Browser | Wait >15 min idle, then open `/discover` or `/health` | First request wakes backend in ~50–60 s; subsequent requests <1 s | Permanent `5xx` or timeout loop |

## 10. Proposed `README.md` Updates (For Review — Not Applied Yet)

Before committing any `README.md` edits in Phase 8, add a concise **Live Production Deployment** table near the top of `README.md`:
- Live Web App: `https://twiggy-genie-gules-phi.vercel.app`
- Live API: `https://twiggy-genie-api-pt6w.onrender.com` (`GET /health`, `GET /ready`, `GET /docs`)
- Public MCP endpoint: `https://twiggy-genie-api-pt6w.onrender.com/mcp` (Streamable HTTP, Bearer auth)
- Evaluator token endpoint: `POST https://twiggy-genie-api-pt6w.onrender.com/api/eval/token`
- Demo payment disclaimer: `"Demo payment — no real money will be deducted."`
- Free-tier note: Render Free spins down after 15 min idle (~50–60 s cold start); Supabase Free pauses after 7 days of inactivity.
- Update Phase 5B/7B links to reference `docs/HOSTED_VERIFICATION_REPORT.md` and `docs/PHASE_7B_FINAL_EVALUATION.md`.

## 11. Known Limitations, Remaining Bugs & Phase 8 Plan

- **Known limitations:**
  - Render Free 15-min idle spin-down (~50–60 s cold start); Supabase Free 7-day inactivity pause.
  - Groq free-tier org quota (`100` req / `8,000` tok observed window).
  - Historical `34/40` (85%) eval baseline preserved (not rerun in Phase 7B to conserve quota).
  - `frontend/src/Hub.tsx` still says `"verified locally"` for the Python SDK (now also verified live).
- **Remaining bugs:**
  - `BUG-01`: **FIXED & VERIFIED LIVE** (`24e6bcb`).
  - `BUG-02` (**Low**, optional bonus): Hinglish `₹` regex + `generic` set (`koi`, `dish`) in `backend/app/agent/language.py` (awaiting approval).
- **Files created/modified in Phase 7B:**
  - Modified & pushed (`24e6bcb`): `frontend/src/Orders.tsx`
  - Created & pushed (`24e6bcb`): `frontend/tests/tracking.test.tsx`, `docs/HOSTED_VERIFICATION_REPORT.md`
  - Created locally (uncommitted): `docs/PHASE_7B_FINAL_EVALUATION.md`
- **Submission readiness:** **Ready for final polish (Phase 8)** — zero submission-blocking bugs remain.

### Recommended Phase 8 Tasks (Stop & Await Approval)
1. *(Optional)* Approve & apply the 2-line `BUG-02` Hinglish fix in `backend/app/agent/language.py` + unit test.
2. Approve updating `README.md` (live URLs, evaluator curl example, free-tier note) and `frontend/src/Hub.tsx` minor copy update.
3. Run your physical-device checks from Section 9 (mic, speaker, GPS, phone layout, external MCP Inspector).
4. Commit final docs (`README.md`, `docs/PHASE_7B_FINAL_EVALUATION.md`) and submit on the AccioJob portal before **27 December 2026, 11:59 PM IST**.
5. Warm up Render (`GET /health`) and confirm Supabase is active before organizer evaluation begins.
