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
- [x] `BUG-02` (Hinglish `₹` regex + `koi`/`dish` vocabulary) fixed and regression-tested (pending Phase 8 push & smoke test).
- [x] `README.md`, `ARCHITECTURE.md`, `docs/HOSTED_VERIFICATION_REPORT.md`, `docs/PHASE_7B_FINAL_EVALUATION.md`, `docs/PHASE_8_FINAL_REPORT.md` ready.
- [ ] **Manual check — Physical device verification** (`MANUAL_TEST_REQUIRED`):
  - [ ] Microphone & speech recognition on `/chat`
  - [ ] Speaker TTS playback & Stop button on `/chat`
  - [ ] Physical GPS permission grant/deny & manual fallback on `/profile`
  - [ ] Mobile layout on physical Android/iOS phone
  - [ ] External MCP Inspector connected to `https://twiggy-genie-api-pt6w.onrender.com/mcp`
  - [ ] Render cold-start wake-up after >15 min idle
- [ ] **Manual check — Demo video:** Check portal for exact duration/format requirements; record using [DEMO_VIDEO_SCRIPT.md](DEMO_VIDEO_SCRIPT.md) if required.
- [ ] **Manual check — Submission portal:** Copy official submission portal link from AccioJob dashboard (not stored in workspace), fill all required fields, attach video if required, and submit before **27 December 2026, 11:59 PM IST**.
- [ ] **Warm-up before judging window:** Hit `https://twiggy-genie-api-pt6w.onrender.com/ready` and confirm Supabase project is active (not paused).
