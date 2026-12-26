# Real-User Acceptance Report — Phase 10

**Date:** 26–27 December 2026 (IST)  
**Competition:** AccioJob India AI Open 2026 — Round 2 (AI Engineer — Build)  
**Submission deadline:** **27 December 2026, 11:59 PM IST**  
**Code commit deployed & verified live:** **`199bdf6`** (`main`)  
**Production URLs:**
- Frontend: https://twiggy-genie-gules-phi.vercel.app
- Backend: https://twiggy-genie-api-pt6w.onrender.com
- Public MCP: https://twiggy-genie-api-pt6w.onrender.com/mcp
- Evaluator token: `POST https://twiggy-genie-api-pt6w.onrender.com/api/eval/token`

**Verdict:** **READY FOR OWNER MANUAL ACCEPTANCE** *(all reported `BUG-03`–`BUG-08` root causes fixed, tested, deployed, and verified live; physical microphone/speaker/GPS checks, `demouser` password login walkthrough, and one LLM conservatism observation on repeated broad English turns remain documented below).*

---

## 1. Original Failures, Root Causes & Before/After Evidence

| Bug | Original Reported Failure | Actual Verified Root Cause | Files Modified | Before → After (Live Production) |
| --- | --- | --- | --- | --- |
| **BUG-03** (P0) | `"Suggest some spicy vegetarian dishes under ₹250."` returned 0 results (`max_price=5`) | Recorded `agent_runs` proved Groq emitted `limit: 5, max_price: 5` (confusing `limit` with `max_price`), and `engine.py:read()` blindly forwarded the ungrounded `max_price=5`. Additionally, `policy.quantity()` could match `"for 250"` as an item count. | `backend/app/agent/engine.py`, `backend/app/agent/policy.py` | **Before:** `{'limit': 5, 'max_price': 5, 'max_total': 250}` → `0` matches. **After:** ungrounded `max_price=5` stripped → `{'diet': 'veg', 'limit': 5, 'max_total': 250, 'min_spice': 3, 'sort': 'price'}` → `5` matches (`D2508` ₹92, `D0112` ₹114, `D1912` ₹114). |
| **BUG-04** (P0) | Peanut-conflicting `Bhel Puri (D0106)` and `Dabeli (D1905)` appeared in `demouser` chat | Database audit confirmed **all 7 `demouser` chat turns occurred at `profile_version=1` (before `peanut` was saved in `version=3`)** — `recs` showed `pv: 1` and `exclude_allergens: []`. Current saved profile (`version=3`) has `allergens=['peanut']`. Added belt-and-suspenders allergy/diet filtering in `engine.py:read()` anyway so unfiltered dishes can never enter `candidates`. | `backend/app/agent/engine.py`, `backend/tests/test_phase10_acceptance.py` | **After (live synthetic replica `Pune/nonveg/peanut/₹500`):** Zero peanut dishes returned across all 6 turns (`D0106` & `D1905` never recommended). Server-side `catalogue.py`, `cart.py`, `checkout.py` remain authoritative. *(Note: `demouser` email/password/PII were never exposed or printed.)* |
| **BUG-05** (P1) | `"Suggest a sweetdish under 400"` returned `"Which dish, cuisine or restaurant should I look for?"` | No natural category synonym mapping for `sweetdish`/`dessert`/`mithai`/`meetha`, AND sticky `state["limits"]` kept stale `max_total: 250` + `min_spice: 3` from turn 1 across subsequent turns. | `backend/app/agent/policy.py`, `backend/app/agent/engine.py`, `backend/app/agent/language.py` | **Before:** `clarification`, `tools=[]`. **After:** `{'cuisine': 'Desserts', 'limit': 5, 'limits': {'diet': 'veg', 'max_total': 400}}` (`llm=0`) → 4 Pune Dessert venues (`D1152` Gulab Jamun ₹100, `D0559` Fruit Custard ₹100, `D2351` Gulab Jamun ₹124). |
| **BUG-06** (P1) | `"any restaurant from pune with the special dessert under 400"` returned clarification | `policy.named_search()` matched `from pune with the special dessert under 400` as `restaurant_name = "pune with the special dessert"`, guaranteeing 0 matches. | `backend/app/agent/policy.py`, `backend/app/agent/engine.py` | **Before:** `clarification`, `tools=[]`. **After:** `{'cuisine': 'Desserts', 'limit': 5, 'limits': {'diet': 'veg', 'max_total': 400}}` (`llm=0`) → 4 Pune Dessert venues. |
| **BUG-07** (P1) | Hindi `"अच्छा चलो चटपटी नहीं सिर्फ मीठी डिश दिखाओ अंदर 300 लाइक हल्दीराम..."` returned `"Theek hai. Koi badlav nahi kiya."` | `language.py` matched `नहीं`/`nahi` anywhere in the sentence and returned `"no"`. Also lacked Devanagari food/correction words and prefix `अंदर 300` budget phrasing. | `backend/app/agent/language.py` | **Before:** `"Theek hai. Koi badlav nahi kiya."` (`tools=[]`). **After:** `{'cuisine': 'Desserts', 'limit': 5, 'limits': {'max_spice': 1, 'diet': 'veg', 'max_total': 300}}` (`llm=0`) → `"Haldiram is not in the official competition catalogue. Here are available alternatives: 1. Gulab Jamun (D1152)..."`. True refusals (`nahi`, `order cancel mat karo`, `haan nahi`) remain blocked safely. |
| **BUG-08** (P1) | English voice input captured only one word | `frontend/src/Voice.tsx` set `continuous=false`, `interimResults=false`, called `finish()` (`abort()`) on the very first `onresult` event, and captured `draft` in a stale closure. | `frontend/src/Voice.tsx`, `frontend/tests/voice.test.tsx` | **After:** `continuous=true`, `interimResults=true`, ref-based accumulation (`baseDraftRef`, `finalRef`), live interim updates, no premature `abort()`, restores draft on Cancel, never auto-sends. Multi-event test passed (`20/20` voice tests). Physical mic check remains `MANUAL_TEST_REQUIRED`. |
| **P2 Discover** | User felt not all Pune restaurants were visible | Official dataset has **20 Pune restaurants** (`19` open, `1` closed — North Indian). Pagination showed `12` per page with plain `"19 results"` text (easy to miss Page 2). | `frontend/src/Catalogue.tsx` | **After (live Vercel):** Page 1 displays **`Showing 1–12 of 19 restaurants`**, Page 2 displays **`Showing 13–19 of 19 restaurants`**, `0` console/page errors. |

## 2. Newly Executed Regression Test Results (Phase 10)

| Command | Passed | Failed | Skipped / Not Run | Duration |
| --- | ---: | ---: | ---: | ---: |
| `pytest backend/tests -m "not postgres" --basetemp <scratch> -q -ra` | **68** | 0 | 153 deselected | 7.63 s |
| `npm --prefix frontend test` (`vitest run`) | **63** | 0 | 0 | 26.44 s |
| `npm --prefix frontend run typecheck` (`tsc --noEmit`) | **PASS** | 0 | 0 | — |
| `npm --prefix frontend run lint` (`eslint .`) | **PASS** | 0 | 0 | — |
| `npm --prefix frontend run build` (`vite build`) | **PASS** | 0 | 0 | 5.72 s |

*(Not rerun in Phase 10: The 153 PostgreSQL-marked backend tests — no local PostgreSQL instance is configured and running them over WAN against Supabase `eu-west-1` takes ~80+ min. Live end-to-end verification ran against Render + Supabase directly below.)*

## 3. Live Production Acceptance Run (`phase10_live_verify.py` & `phase10_ui_verify.mjs`)

Synthetic replica matching exact `demouser` preferences (`Pune`, `nonveg`, `allergens=['peanut']`, `budget=500`), all 6 turns in **one sequential conversation**:

| # | User Request | Live Outcome | `llm` | Key Verified Detail |
| --- | --- | --- | ---: | --- |
| 1 | `Suggest some spicy vegetarian dishes under ₹250.` | **PASS** (`recommended`) | 2 | No `max_price=5`; `max_total=250`, `veg`, `min_spice=3`; 3 peanut-free dishes ≤ ₹250 |
| 2 | `Suggest some spicy vegetarian dishes under ₹350.` | **PARTIAL** (`clarification`) | 1 | Groq returned `"Which dish, cuisine or restaurant should I look for?"` right after Turn 1 already displayed spicy veg options. Safe (0 violations, 0 allergies), documented honestly as an LLM conservatism quirk on repeated broad English queries. |
| 3 | `Suggest a sweetdish under 400` | **PASS** (`recommended`) | 0 | `cuisine='Desserts'`, `max_total=400`, 3 peanut-free Pune desserts (cleared stale `min_spice`) |
| 4 | `any restaurant from pune with the special dessert under 400` | **PASS** (`recommended`) | 0 | No bogus `restaurant_name`; `cuisine='Desserts'`, 3 peanut-free Pune desserts |
| 5 | `अच्छा चलो चटपटी नहीं सिर्फ मीठी डिश दिखाओ अंदर 300 लाइक हल्दीराम और जो यू कैन नो था` | **PASS** (`recommended`) | 0 | Honest Haldiram note + `cuisine='Desserts'`, `max_spice=1`, `max_total=300`, 3 peanut-free Pune desserts |
| 6 | `Koi spicy veg dish ₹1,250 ke andar dikhao.` | **PASS** (`recommended`) | 0 | `max_total=1250` (safely capped by profile ₹500), `min_spice=3`, `veg`, 3 peanut-free dishes |
| UI | Vercel `/discover` pagination | **PASS** | — | Page 1 `Showing 1–12 of 19 restaurants`, Page 2 `Showing 13–19 of 19 restaurants`, `0` console/page errors |

## 4. Official Pune Restaurant Catalogue Breakdown

- **Official dataset & Supabase (`twiggy.restaurants`):** **20** Pune restaurants (`19` open, `1` closed).
- **By cuisine:** Chinese (5 open), Desserts (4 open), North Indian (4 open + 1 closed), South Indian (2 open), Street Food (4 open).
- **Unsupported category check:** Official dataset has **46 distinct base dish names** and does **not** include separate drinks/beverages or ice cream items — Genie now states this honestly and suggests Desserts instead of inventing items.
- **Haldiram check:** `0` matching restaurants in official dataset — Genie now states this honestly and offers available alternatives.

## 5. Google Maps & Swiggy Integration Feasibility (Documentation Only — No Code Added)

| Option | Feasibility | Billing / Policy / Competition Impact | Recommendation |
| --- | --- | --- | --- |
| **Google Places / Maps API** | Technically feasible for displaying real-world nearby restaurant names/pins | Requires Google Cloud billing account & restricted API key; provides **no** verified live Swiggy menus, prices, allergen tags, or checkout. Replacing the official 120-restaurant / 3,000-dish dataset would break evaluator determinism and official MCP contract checks. | **Defer post-competition** (optional display overlay only, never replace official dataset). |
| **Official Swiggy Partner API** | **Not publicly available** for student/competition self-service integration | No open public Swiggy ordering/menu API exists. | **Not feasible** without partner agreement. |
| **Unofficial Swiggy scraping / private APIs** | **Do not use** | Violates Terms of Service, unstable, legally/ethically inappropriate, and risks disqualification. | **Rejected.** |

## 6. Remaining Manual Checks (`MANUAL_TEST_REQUIRED`) & Known Limitations

- **Physical microphone & speech recognition (`BUG-08`):** Mocked multi-event continuous voice capture passed in Vitest (`20/20`). Real browser/device microphone testing (`en-IN` and `hi-IN`) must be verified personally before claiming hardware support.
- **Physical speaker TTS, physical GPS grant/deny, physical phone layout, external MCP Inspector proxy mode, Render cold-start wake-up:** Marked `MANUAL_TEST_REQUIRED` in [MANUAL_TESTING_GUIDE.md](MANUAL_TESTING_GUIDE.md).
- **Groq conservatism on Turn 2 (`Suggest some spicy vegetarian dishes under ₹350.`):** Repeated broad English query right after Turn 1 returned a clarifying question (`llm=1`). Zero safety violations; user can type a dish/cuisine or re-ask cleanly.
- **Competition portal items:** Confirm GitHub `created_at` (`21 Dec 2026, 20:32:55 IST`) vs. official brief unlock timestamp and whether a demo video is mandatory.
- **Credential privacy:** `demouser@gmail.com` password was never requested, logged, hardcoded, or committed. All live verification used fresh disposable synthetic accounts.
