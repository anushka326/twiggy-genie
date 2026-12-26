# Final Submission Checklist — AccioJob India AI Open 2026 (Round 2)

**Track:** AI Engineer — Build  
**Submission deadline:** **27 December 2026, 11:59 PM IST**  
**Status:** Ready pending manual device checks, optional demo video recording, and organizer unlock-date confirmation. *(Do NOT submit on the user's behalf.)*

## 1. Verified Public Links (Ready to Copy)

| Field | Value |
| --- | --- |
| **Live Web App URL** | `https://twiggy-genie-gules-phi.vercel.app` |
| **Live Backend API URL** | `https://twiggy-genie-api-pt6w.onrender.com` |
| **Health / Readiness** | `https://twiggy-genie-api-pt6w.onrender.com/health` · `/ready` · `/docs` |
| **Public MCP Endpoint** | `https://twiggy-genie-api-pt6w.onrender.com/mcp` |
| **Evaluator Token Endpoint** | `POST https://twiggy-genie-api-pt6w.onrender.com/api/eval/token` |
| **GitHub Repository (Public)** | `https://github.com/anushka326/twiggy-genie` |
| **Branch** | `main` |
| **Author** | Anushka Pise (`anushka326`) |

## 2. Ready-to-Copy Portal Descriptions (Known Fields Only)

*Only use the fields your AccioJob portal form actually asks for.*

- **Short Project Description:**
  > Twiggy Genie is a full-stack AI food-ordering web app and authenticated remote Streamable HTTP MCP server built with FastAPI, SQLAlchemy, Supabase PostgreSQL, the official Python MCP SDK, Groq (`openai/gpt-oss-120b`), and React/Vite/TypeScript. All dietary, allergen, budget, closed-restaurant, ownership, prompt-injection, and two-step confirmation rules (including a separate second challenge strictly above ₹2,000) are enforced deterministically in backend code and database transactions. Checkout and delivery are simulated — no real payment or delivery occurs.
- **How Evaluators Obtain a Test Token:**
  > `POST https://twiggy-genie-api-pt6w.onrender.com/api/eval/token` with `{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}` returns `{"token":"..."}`. Pass `Authorization: Bearer <token>` to `https://twiggy-genie-api-pt6w.onrender.com/mcp` over Streamable HTTP. All eight required tools (`search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`) are exposed.
- **Known Limitations / Disclosures:**
  > Render Free spins down after 15 minutes of inactivity (~50–60 s cold start). Supabase Free pauses after 7 days of inactivity. Groq free-tier org quota applies. Orders and payments are simulated (`Demo payment — no real money will be deducted.`). Historical internal 40-intent evaluation: 34/40 (85%), 0 constraint violations; independent MCP suite: 48/48.

## 3. Checklist Before Clicking Submit

- [x] Public GitHub repository verified (`private: False`, `visibility: public`).
- [ ] **Manual check — Repo creation eligibility:** GitHub reports `created_at = 2026-12-21T15:02:55Z` (`21 Dec 2026, 20:32:55 IST`). Verify this is **after** the official AccioJob Round 2 brief unlock timestamp (portal/email timestamp not present in workspace).
- [x] Official dataset (`1797832421911-twiggy_genie_v1.zip`, `data/raw/*`) excluded from Git.
- [x] Zero secrets, `.env` files, or API keys in Git or frontend production bundle.
- [x] Backend live on Render (`GET /health` 200, `GET /ready` 200, Supabase `0004_food_memory`, 120 restaurants, 3,000 dishes).
- [x] Frontend live on Vercel (exact Render URL baked into `VITE_API_BASE_URL`, exact Vercel origin set in `ALLOWED_WEB_ORIGIN`).
- [x] All 8 official MCP tools verified live via independent Python MCP SDK over HTTPS.
- [x] `BUG-01` (order-specific SSE HTTP 405) fixed, deployed, and verified live (`HTTP 200 text/event-stream`).
- [x] `F-05` fallback polling test strengthened with fake timers verifying exact 10-second polling after SSE `503` (`frontend/tests/tracking.test.tsx`).
- [x] `BUG-02` + `F-03` + `F-04` (Hinglish `₹`, Western/Indian comma grouping like `₹1,250` / `₹1,25,000`, `250/-`, `koi`/`dish`, malformed-number rejection) fixed and unit-tested (`backend/app/agent/language.py`, `backend/tests/test_multilingual.py`).
- [x] `F-02` resolved: sanitized `docs/PHASE_8_FINAL_REPORT.md` published so all `README.md` relative links resolve on GitHub.
- [x] `F-06` documented: strict production origin validation retained; proxy-mode MCP Inspector instructions added to [MANUAL_TESTING_GUIDE.md](MANUAL_TESTING_GUIDE.md#connecting-external-mcp-inspector-to-production-proxy-mode--f-06).
- [x] `BUG-03`–`BUG-08` & Discover pagination fixed, deployed (`199bdf6`), and verified live (see [REAL_USER_ACCEPTANCE_REPORT.md](REAL_USER_ACCEPTANCE_REPORT.md) — **68/68** backend unit tests, **63/63** frontend Vitest + build).
- [x] `README.md`, `ARCHITECTURE.md`, `COPYRIGHT.md`, `docs/HOSTED_VERIFICATION_REPORT.md`, `docs/PHASE_7B_FINAL_EVALUATION.md`, `docs/PHASE_8_FINAL_REPORT.md`, `docs/PHASE_9_FINAL_REPORT.md`, `docs/REAL_USER_ACCEPTANCE_REPORT.md`, and `docs/MANUAL_TESTING_GUIDE.md` ready.
- [ ] **Manual check — Confirm Render deployed commit (`F-01`):** Open Render Dashboard → `twiggy-genie-api` → **Events** and confirm the latest commit on `main` shows **`Live`** (trigger **Manual Deploy → Deploy latest commit** if needed).
- [ ] **Manual check — Physical device verification** (`MANUAL_TEST_REQUIRED` — see `P01–P18` in [MANUAL_TESTING_GUIDE.md](MANUAL_TESTING_GUIDE.md#production-quick-test-checklist-deployed-app)):
  - [ ] Microphone & speech recognition on `/chat` (`P14`)
  - [ ] Speaker TTS playback & Stop button on `/chat` (`P15`)
  - [ ] Physical GPS permission grant/deny & manual fallback on `/profile` (`P16`)
  - [ ] Mobile layout on physical Android/iOS phone (`P17`)
  - [ ] External MCP Inspector (proxy mode) connected to `https://twiggy-genie-api-pt6w.onrender.com/mcp` (`P18`)
  - [ ] Render cold-start wake-up after >15 min idle (`P01`)
- [ ] **Manual check — Demo video:** `PROBLEM_STATEMENT.md` does **not** specify whether a demo video is mandatory or optional, nor a duration/format. Check the AccioJob submission portal; if required or desired, record using [DEMO_VIDEO_SCRIPT.md](DEMO_VIDEO_SCRIPT.md).
- [ ] **Manual check — Submission portal:** Copy official submission portal link from AccioJob dashboard (not stored in workspace), fill all required fields, attach video if required, and submit before **27 December 2026, 11:59 PM IST**.
- [ ] **Warm-up before judging window:** Hit `https://twiggy-genie-api-pt6w.onrender.com/ready` and confirm Supabase project is active (not paused).
