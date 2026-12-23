# Phase 5B browser test record

23 December 2026. **Two live Playwright tests passed in separate runs** with local Chrome, Vite, FastAPI, authenticated MCP and development Supabase. The main test used the configured Groq provider. No HTTP response was mocked in the live tests. All approvals were scripted simulation inputs. No commercial orders or payments were made.

## Main exercise

[The live test](../frontend/tests/browser/live.spec.ts) passed in 5.3 minutes. The test used a generated development member with Bengaluru coordinates, vegetarian diet, peanut and egg exclusions and a ₹3,500 saved budget.

- Opened the landing page, developer hub and normal member registration. Completed onboarding and loaded chat. Exercised 360, 768, 1280 and 1440 px widths. Checked document width and composer visibility.
- Opened real restaurant discovery and the R001 menu. Verified that the restaurant search string did not leak into dish search.
- Asked for a vegetarian dosa under ₹800 within 45 minutes at Chaat Hub 1. Observed authenticated event frames and the actual search trace. Expanded the trace, added the recommended Masala Dosa and changed the quantity to two through chat. The shared panel showed ₹572 and a tighter ₹800 cap.
- Observed dietary and egg exclusion refusals for plain-language requests. Separate authenticated browser probes of the direct cart API rejected D0002 for diet and D0010 for peanut. Increasing the two-dosa quantity from the cart UI triggered `BUDGET_EXCEEDED` and retained two items.
- Requested a preview, refreshed, verified the approval control and checked the member had zero orders. A typed approval created the ₹572 receipt. Observed PLACED and ACCEPTED events from the server and opened history.
- Started a separate chat and selected 21 units of D1354 through menu controls. A rapid double activation of the first confirmation produced the extra challenge and no receipt. The warning survived reload. A second explicit action placed ₹2,100. Cancellation used the actual endpoint after explicit confirmation and the status became CANCELLED.
- Logged out, attempted to open Orders, was sent to login and signed back in. The original Orders destination showed exactly two purchases. Logged out again. The final test observed no uncaught page errors.

### Live measurements

Times below span the browser action through completion of the corresponding server stream. They include network and server time and exclude later history refreshes. They are distinct from page load measurements. These are representative development checks outside the official M6 score.

| Outcome | MCP calls | Browser ms | Groq requests | Input / output tokens |
| --- | --- | ---: | ---: | ---: |
| recommended | search_restaurants | 17832 | 2 | 5553 / 173 |
| cart_updated | add_to_cart | 14422 | 1 | 1161 / 47 |
| cart_updated | view_cart,add_to_cart | 17970 | 1 | 1318 / 54 |
| DIET_CONFLICT | — | 7502 | 0 | — |
| ALLERGEN_CONFLICT | — | 8584 | 0 | — |
| awaiting_approval | preview_order | 17026 | 0 | — |
| placed | place_order | 21405 | 0 | — |
| awaiting_approval | preview_order | 16912 | 0 | — |
| awaiting_additional_approval | place_order | 13677 | 0 | — |
| placed | place_order | 20015 | 0 | — |

Ten user turns took 155,345 ms in total, averaging 15.53 seconds. Four provider calls reported 8,032 input and 274 output tokens. Pricing remains unknown. Trace counts exclude discovery, REST probes, history and tracking reads. On this final development page load, Navigation Timing reported 2,574 ms and the first contentful paint entry was 3,436 ms. These single observations are sensitive to local machine load and Vite startup. No Lighthouse score was collected.

## Mobile safety exercise

[The separate 360 × 800 test](../frontend/tests/browser/guardrails.spec.ts) passed in 1.5 minutes. It created a different development member and used the real menu, cart drawer and MCP preview. Changing the quantity invalidated the first approval. A second quote in the same conversation was disabled after advancing the browser's clock by 310 seconds. The server clock was unchanged. Actual backend expiry is covered separately by the Python tests. The test used Escape, cleared the cart through DELETE, switched conversations, reopened the saved two-turn thread and verified zero orders. No Groq planning or approval was necessary.

## Problems found while testing

1. Restaurant search and dish search initially shared component state. Searching Chaat Hub 1 opened its menu with that string as a dish filter. The keyed menu now starts with the correct filters. The test checks the input.
2. Chrome discarded the event-stream response body before Playwright's DevTools read. The harness now reads an in-browser response clone. The original authenticated stream goes to the production parser untouched.
3. One direct-ID request to Groq returned `INVALID_MODEL_RESPONSE` before a tool call. No edit was claimed. The final exercise separately verifies natural-language refusals and direct Commerce denial of the catalogue IDs. The original provider failure remains a reliability case for M6.
4. Login initially had two competing redirects and sometimes returned users to a new chat. A single authenticated router redirect now validates and restores the requested private path. The complete rerun passed.

Six synthetic member registrations across development runs were accepted. Two main runs reached both simulated orders, including the run that caught the sign-in redirect. Both high-value orders were cancelled. The two standard orders were left to the simulator. The earlier failed tests may have left a cart or pending conversation. No development database reset was performed.

## Visual review

The 19 saved PNGs below were captured from running screens and visually inspected. The desktop columns, tablet drawer layout, mobile composer, text wrapping, picture rendering, preview and high-value dialog were checked. The desktop order identifiers are masked in screenshots. Example coordinates and the simulation address belong to a synthetic test profile. The screens contain no member email, password, bearer or private checkout credential. A name may briefly display as the returned restaurant ID during a menu lookup. Physical keyboard behavior, screen readers, Safari and Firefox remain unverified.

- [Public landing page](screenshots/phase-5b/01-landing.png)
- [Sign up](screenshots/phase-5b/02-signup.png)
- [Profile onboarding with synthetic data](screenshots/phase-5b/03-onboarding.png)
- [Empty Genie workspace](screenshots/phase-5b/04-genie.png)
- [Active conversation and expanded MCP trace](screenshots/phase-5b/05-conversation.png)
- [Structured recommendation](screenshots/phase-5b/06-recommendation.png)
- [Restaurant discovery](screenshots/phase-5b/07-discover.png)
- [Real restaurant menu](screenshots/phase-5b/08-menu.png)
- [Shared cart after a chat edit](screenshots/phase-5b/09-cart.png)
- [Restored ordinary preview](screenshots/phase-5b/10-preview.png)
- [Separate high-value warning](screenshots/phase-5b/11-high-value.png)
- [Accepted order and timestamps](screenshots/phase-5b/12-tracking.png)
- [Order history](screenshots/phase-5b/13-history.png)
- [MCP Developer Hub](screenshots/phase-5b/14-hub.png)
- [360 px mobile workspace](screenshots/phase-5b/15-mobile.png)
- [Cancelled high-value simulation](screenshots/phase-5b/16-cancelled.png)
- [768 px tablet](screenshots/phase-5b/genie-768.png)
- [1280 px laptop](screenshots/phase-5b/genie-1280.png)
- [1440 px desktop](screenshots/phase-5b/genie-1440.png)

## Reproduction

Use the [PowerShell setup](PHASE_5B_REPORT.md) first. From `frontend` with both development servers running, the two independent exercises can be run individually.

```powershell
$env:TWIGGY_SIMULATE = "1"
npm.cmd run e2e -- live.spec.ts
npm.cmd run e2e -- guardrails.spec.ts
Remove-Item Env:\TWIGGY_SIMULATE
```

The 26 Vitest checks use isolated inputs and mocked network failures. They cover the parser, identity, error handling, rendering, prompt attachment, stale and expired state, both approvals, cart synchronization, redaction and terminal status logic. They are separate from these browser observations.
