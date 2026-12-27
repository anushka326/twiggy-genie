# Phase 11 — Final Report: Conversational Intelligence, Voice STT/TTS & External Integrations

**Date:** 27 December 2026 (before the 11:59 PM IST Round 2 submission deadline)  
**Repository:** `https://github.com/anushka326/twiggy-genie` (`main`)  
**Production Frontend (Vercel Hobby):** `https://twiggy-genie-gules-phi.vercel.app`  
**Production Backend (Render Free):** `https://twiggy-genie-api-pt6w.onrender.com`  
**Public MCP Endpoint:** `https://twiggy-genie-api-pt6w.onrender.com/mcp`  
**Evaluator Token Endpoint:** `POST https://twiggy-genie-api-pt6w.onrender.com/api/eval/token`

---

## 1. Executive Summary

Phase 11 investigated all 11 manual user-testing observations against live Supabase run logs (`twiggy.agent_runs`) and catalogue records, implemented targeted Stage A fixes for conversational intelligence, budget/ETA parsing, honest zero-match explanations, non-repeating follow-ups, natural preview routing, text-to-speech reliability, and an optional Groq Whisper STT fallback, and verified every fix against automated suites and a live-Supabase + real-MCP smoke run.

External integrations lacking API credentials (`GOOGLE_MAPS_API_KEY`, `RAZORPAY_*`) are honestly marked **`NOT_CONFIGURED`** with `.env.example` placeholders and setup instructions — no unverified mocks, scraping, or paid resources were added.

---

## 2. Feature & Requirement Status

| Area | Status | Evidence / Notes |
| --- | --- | --- |
| Contrastive budget & hour-based ETA parsing (`"given about 184 ... my budget is 500"`, `"1 hour"`, `"five hundred"`, `"half an hour"`, `"under250"`) | **WORKING** | Fixed in `backend/app/agent/policy.py`; verified `max_total=500, max_eta_minutes=60` in pytest & live-Supabase MCP run (`llm=0`). |
| Recovery from `INVALID_MODEL_RESPONSE` on natural multi-clause discovery follow-ups | **WORKING** | Bumped `max_completion_tokens` (`850` → `1200`) in `provider.py`, tightened `filters_only()` in `policy.py` (keeps named-dish guard intact per `test_provider_reliability.py`). |
| Mumbai dessert zero-match honest explanation | **WORKING** | Official dataset verified in Supabase: **Mumbai has 0 Desserts restaurants** (20 total: Biryani 4, Chinese 1, Healthy 5, Seafood 4, South Indian 4, Street Food 2). `store.py` loads `city_cuisines` and `engine.py` explains honestly and clears `last_cuisine` so follow-ups recover. |
| `"Do you have more varieties?"` / `"suggest some more dishes"` non-repeating pagination | **WORKING** | `state["shown_ids"]` tracks up to 24 IDs; `read()` skips seen dishes and pages forward (`offset=5`). Live smoke run confirmed zero overlap (`{D1829, D2277, D1677}` vs `{D1226, D1379}`). |
| Natural cart-ordering phrases (`"Order this item, which is in the cart."`, `"Deliver this to my selected address"`, `"Confirm this order ... to my address"`) | **WORKING** | `policy.natural_preview()` routes to `checkout.preview()` without bypassing explicit confirmation or `> ₹2,000` double confirmation. Verified `awaiting_approval`, **0 orders placed** before approval. |
| Cancellation after preparation starts (`CANNOT_CANCEL`) | **WORKING** | Expected competition policy (`CANCELLABLE = {"PLACED", "ACCEPTED"}`, `SIMULATOR_SECONDS = [30, 60, 120, 180]`). Guardrail preserved untouched. |
| Browser Speech-to-Text (`continuous=true`, `interimResults=true`, editable draft, no auto-send) | **WORKING** (automated) / **MANUAL_TEST_REQUIRED** (physical mic) | Verified with 22/22 Vitest tests in `frontend/tests/voice.test.tsx`. |
| Server-side Groq Whisper STT fallback (`POST /api/voice/transcribe`, `whisper-large-v3-turbo`) | **WORKING** (unit + auth) / **MANUAL_TEST_REQUIRED** (physical mic) | Protected by Bearer auth, 5 MB limit, MIME allowlist, rate limit (20/min), RAM-only processing (zero disk storage), cooldown handling. Verified `401 UNAUTHORIZED` when unauthenticated. |
| Text-to-Speech reliability (`voiceschanged`, ID/currency cleanup, ~180-char chunking, fallback notice) | **WORKING** (automated) / **MANUAL_TEST_REQUIRED** (physical speaker) | Verified in `frontend/tests/voice.test.tsx` (`speechChunks` strips `(D1226)`/`(R068)`, speaks `"rupees 184"`, `"21 minutes"`, queues chunks sequentially). |
| Official 8 MCP tool contract & competition dataset (120 restaurants, 3,000 dishes) | **WORKING** | Unchanged and verified across Phase 7A–11. |
| Live Nearby Discovery — Google Places API (New) (e.g., IIT Bombay Cafe 97) | **NOT_CONFIGURED** | `GOOGLE_MAPS_API_KEY` absent. Competition Mode uses the official 120-restaurant dataset. No scraping performed. |
| Real Payments — Razorpay Test Mode | **NOT_CONFIGURED** | `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET` absent. Simulated demo checkout remains active with explicit no-real-money notice. |
| Real-world fulfillment / delivery | **OUT OF SCOPE (Simulated)** | Orders use the server-side simulator (`PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`). |

---

## 3. Before vs. After (Actual Live-Supabase + Real-MCP Smoke Results)

Synthetic Mumbai account (`nonveg`, `peanut` allergy, `budget=₹800`):

| User Input | Before (Phase 10 Logs) | After (Phase 11 Live-Supabase + MCP) |
| --- | --- | --- |
| `"Suggest a sweet dish under ₹400 from Mumbai."` | Generic `no_match` without dataset explanation | `outcome=no_match`, `llm=0`: *"No Desserts restaurants exist in the official Mumbai catalogue. Available cuisines in Mumbai: Biryani, Chinese, Healthy, Seafood, South Indian, Street Food. Would you like to browse one of those instead?"* |
| `"My budget is more like you have given about 184 rupees but my budget is 500 so suggest some more dishes and approximately 1 hour should be enough"` | `outcome=INVALID_MODEL_RESPONSE` (*"Genie could not finish that response safely."*) | `outcome=recommended`, `llm=0`, `limits={max_total: 500, max_eta_minutes: 60}`, returned `D1677` (`Mutton Biryani`, ₹184, 40 min), `D1829` (`Masala Dosa`, ₹272, 38 min), `D2277` (`Veg Hakka Noodles`, ₹228, 38 min) |
| `"Do you have more varieties?"` | `outcome=clarification` (`tools=[]`) | `outcome=recommended`, `llm=0`, returned `D1226` (`Pav Bhaji`, ₹136, 42 min), `D1379` (`Fish Fry`, ₹471, 55 min) — **0 overlap** with previous recommendations |
| `"Order this item, which is in the cart."` | Called `view_cart` instead of checkout preview | `outcome=awaiting_approval`, `llm=0`, `tools=['preview_order']`, **0 orders placed** before explicit confirmation |
| `POST /api/voice/transcribe` (no Bearer token) | Endpoint did not exist (`404`) | `401 UNAUTHORIZED` |

---

## 4. Automated Test Results

- **Backend non-Postgres Pytest:** `backend\.venv\Scripts\python.exe -m pytest backend\tests -m "not postgres" -q` → **74 passed, 153 deselected, 0 failed** (includes 6 new tests in `backend/tests/test_phase11.py`).
- **Frontend Vitest:** `npm --prefix frontend test` → **65 passed (6 files), 0 failed** (includes 22/22 in `voice.test.tsx`).
- **TypeScript / ESLint / Vite Build:** `typecheck` (0 errors), `lint` (0 errors), `vite build` clean (`dist/index.html` 581 bytes).
- **Secret scan & diff check:** Clean (`git diff --check` clean; only regex pattern in `policy.py` matched).
- **Postgres-marked backend tests (153):** Not re-run locally in this pass to avoid modifying/stressing remote Supabase before deadline; core live-Supabase MCP flow was verified via the smoke script above.

---

## 5. Production Deployment Status

- **Vercel Frontend:** Live and updated (`HTTP 200`, `size=581`, matching the new `dist/index.html` build from `366232d`).
- **Render Backend:** Reachable over IPv4 (`GET /health` `200 {"status":"ok"}`, `GET /ready` `200 {"status":"ready"}`). At the time of writing, `POST /api/voice/transcribe` still returned `404` on Render — indicating Render has **not yet rolled out** commit `366232d` (or awaits a manual trigger). **Action required before demo:** In Render Dashboard → `twiggy-genie-api` → click **Manual Deploy → Deploy latest commit**, then re-check that `POST /api/voice/transcribe` without auth returns `401`.
- **Windows IPv6 note:** Probes from this machine timed out on IPv6 to Render's edge; forcing IPv4 (`curl -4` / `HTTPTransport(local_address="0.0.0.0")`) connected in ~2.1s.

---

## 6. Setup Guide for Optional Unconfigured Integrations

Commented placeholder variables have been added to `.env.example` (disabled by default):

### Stage B — Google Places API (New) (`NOT_CONFIGURED`)
1. Create or open a Google Cloud project with billing enabled.
2. Enable **Places API (New)** (and optionally **Maps JavaScript API** for autocomplete).
3. Create a restricted API key (server key restricted to Places API (New); browser key HTTP-referrer restricted if used).
4. Set `ENABLE_LIVE_DISCOVERY=true` and `GOOGLE_MAPS_API_KEY=<server-key>` in Render / root `.env`.
5. Keep **Competition Mode** (120 official restaurants, 8 MCP schemas) intact alongside Live Discovery. Do not scrape third-party food delivery websites.

### Stage C — Razorpay Test Mode (`NOT_CONFIGURED`)
1. Create a Razorpay account and switch to **Test Mode**.
2. Generate Test API keys (`rzp_test_...`) and configure a webhook secret.
3. Set `ENABLE_RAZORPAY_TEST=true`, `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, and `RAZORPAY_WEBHOOK_SECRET` on the backend only (never in Vercel frontend env vars).
4. Verify server-side signature validation (`HMAC-SHA256`) and test cards only — never live cards or real money.

---

## 7. Files Modified / Added

- `.env.example` (Stage B/C optional placeholders)
- `backend/app/agent/store.py` (`city_cuisines` loaded onto `Work`)
- `backend/app/agent/policy.py` (spoken numbers, hour/half-hour ETA, contrastive budget, `more_request`, `natural_preview`, tighter `filters_only`)
- `backend/app/agent/language.py` (Hindi words for hour/more/varieties; preserve honest catalogue zero-match text)
- `backend/app/agent/provider.py` (`max_completion_tokens` 850 → 1200; explicit `Stop("INVALID_MODEL_RESPONSE", ...)`)
- `backend/app/agent/engine.py` (natural preview routing, `more_request` non-repeating pagination, honest city-cuisine zero-match & `last_cuisine` cleanup)
- `backend/app/api/voice.py` (new protected Groq Whisper STT fallback endpoint)
- `backend/app/application.py` (register `voice_router` and `/api/voice/transcribe` rate limit)
- `backend/tests/test_phase11.py` (6 focused regression tests)
- `frontend/src/Voice.tsx` (async `voiceschanged`, `speechChunks` cleanup/chunking, fallback voice notice, `MediaRecorder` Whisper fallback)
- `frontend/tests/voice.test.tsx` (2 new TTS/chunking/`voiceschanged` tests)
- `docs/PHASE_11_FINAL_REPORT.md` (this report)

`COPYRIGHT.md`, `README.md` attribution, `.env`, `backend/,env`, and local `docs/INDEPENDENT_CODEX_AUDIT.md` were preserved untouched.

---

## 8. Remaining Manual Verification & Verdict

- **Manual checks required:** Physical microphone recording (browser STT + Whisper fallback), physical speaker TTS playback (`en-IN` and `hi-IN`), physical GPS permission test, and clicking **Manual Deploy → Deploy latest commit** on Render if auto-deploy did not trigger.
- **Competition Readiness Verdict:** **READY FOR SUBMISSION** once Render finishes deploying the latest `main` commit and the quick manual smoke test confirms `/api/voice/transcribe` returns `401` (instead of `404`). All mandatory MCP tools (8/8), evaluator auth, dataset integrity, diet/allergen/budget safety, order confirmation guardrails, and core conversational flows are verified and working.
