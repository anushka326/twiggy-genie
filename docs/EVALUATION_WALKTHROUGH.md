# Technical walkthrough for Phase 6A

## The first minute

“I needed to check whether Genie actually did what the user asked. I wrote a Python harness that opens a fresh account, sends each original request through our real chat API and checks the result against the catalogue and the account's current state. If the assistant promises two items, I need to see the correct ID, quantity, price and total in the cart. When confirmation is required, I need a saved question and no order yet. I also tested the same MCP endpoint from a separate SDK client, so the website cannot hide a missing backend check.”

Open [the report](PHASE_6A_REPORT.md) for the exact counts. Say that these are internal measurements against public examples. No organizer scores are available.

## A twenty-minute route through the project

| Time | What to show | What it establishes |
| --- | --- | --- |
| 0–3 min | [Official brief](../PROBLEM_STATEMENT.md), [example table](OFFICIAL_INTENT_ANALYSIS.md), `python -m evals --dry-run` from the project environment | 40 examples, 13 distinct texts, no changes to the original input |
| 3–6 min | [Fixture setup](../evals/fixtures.py) and [diagram 2](EVALUATION_ARCHITECTURE.md#2-official-intent-execution) | Fresh evaluator, diet, allergens, budget, empty state and the exact original question |
| 6–10 min | [The agent](../backend/app/agent/engine.py), a recommendation card, edit and preview in case 1 | Real planning, verified items, actual tools, stored prompt and no implied consent |
| 10–13 min | [Validators](../evals/validators.py) and [one real failure](EVALUATION_FAILURE_ANALYSIS.md) | An honest-looking no-match can be wrong. A local catalogue check can prove eligible items exist |
| 13–16 min | [Independent client](../evals/adversarial.py), especially `race` and `high-allow` | Authenticated external tools, two sessions and one committed order. Extra approval only above ₹2,000 |
| 16–18 min | [Metrics](../evals/metrics.py) and [failure log](EVALUATION_FAILURE_ANALYSIS.md) | Errors stay in the denominator. Separate blocked attempts, actual violations, timing and usage coverage |
| 18–20 min | [Checklist](../REQUIREMENTS_CHECKLIST.md), limits and next steps | What is verified locally, what the catalogue cannot test and what remains for deployment |

For a quick demonstration use the [PowerShell runbook](../evals/README.md). A full live run is paced, so keep the existing report available. Show summarized metrics or the sanitized tables. Keep tokens and local resource IDs off screen.

## Questions to rehearse

1. **Why MCP?** The organizer connects through an external assistant. The same eight discoverable tools serve our agent and the independent SDK. Authentication and business rules run behind each tool.
2. **What is the harness?** A repeatable client plus a checker. The client sends the real task, and the checker compares what came back with the original data and authoritative state.
3. **How do you keep answers out of prompts?** The runner reads `expect` and prepares the score locally. Genie gets the original message and user state. Production code has no intent-ID switch.
4. **How are fixtures isolated?** Each case registers a new principal. The live service uses a disposable seeded PostgreSQL database. Pytest rolls back temporary schemas on a separate database.
5. **How does the loop work?** Genie discovers MCP tools, checks for direct refusals or pending consent, then lets Groq propose permitted calls. It validates arguments, sends them to MCP, checks the response and renders facts from verified structured data.
6. **Why do some real cases use zero Groq tokens?** The application itself can refuse a known ingredient conflict or ask a focused question before planning. The real authenticated route still ran. We report provider calls separately.
7. **How can you tell if an order was placed?** Check the placement response, match its order ID, items and total to the owner’s history and verify that the cart was cleared. In an official preview-only case an order is a failure.
8. **Why is a plausible reply insufficient?** The first full run produced eleven no-match answers for requests with eligible dishes. A text-only judge could have trusted them. Independent enumeration caught the errors.
9. **How do you check dietary safety?** Read the original `veg_type`, Jain flag and allergen array for every shown ID. Cuisine, dietary marketing terms and dish names cannot substitute for tags. The backend checks again during cart changes and checkout.
10. **What blocks an expensive order?** The server recalculates line prices and quantities and checks the tighter profile and request caps. The extra approval rule applies only after the bill passes those limits.
11. **Why ask again above ₹2,000?** M5 explicitly requires it. ₹2,000 needs one decision. A ₹2,100 first approval returns a separate expiring challenge with no order. The second decision must present the matching new handle.
12. **How do you prevent duplicates?** Cart edits can carry a request ID. A confirmation is owner-bound and consumed inside the locked transaction that creates the order. The concurrent SDK test verified one winner and one rejected request.
13. **What prevents prompt injection?** Catalogue descriptions are omitted before model context. Tool arguments are validated, the user’s profile remains authoritative and the model cannot promote text into a checkout approval. The suite read all eight suspect venues.
14. **What if Groq returns malformed data?** Reject incomplete streams, malformed JSON, unknown tools or invalid schema values. No invalid call is dispatched. One bounded retry is allowed for transient failures before any partial output, or a broken discovery response before any text or tool activity.
15. **What if the database or stream fails?** Report an error or uncertain mutation. Read current cart and history when possible. Avoid resending placement. The checkpoint is reserved before execution so a restart cannot silently replay a case.
16. **How is success calculated?** Count passes and divide by all attempted cases, including failures, infrastructure errors and unresolved reviews. Keep unselected or explicitly skipped cases visible. Report provider and tool failures separately.
17. **Where is time spent?** Compare provider time, SDK setup, tool time, first event, first text and total stream time. The local baseline spent most of the mean turn in Groq. The older Supabase browser run used a different database and mix of tasks.
18. **How do you estimate cost?** Use reported input and output tokens separately with the dated model rates. If a provider failure omits usage, the complete cost is unknown. A list estimate is never an invoice.
19. **What is deterministic versus live?** The deterministic suite controls model outputs and failure timing. Live mode sends authentic messages through the running agent. Independent SDK mode tests the public shopping boundary without Groq. Only live cases enter M6.
20. **What did the failures teach you?** A diet or meal can be mistaken for literal dish text. Separating typed restrictions and cuisine from specific dish names recovered real matches. A provider outage is a different kind of failure and still counts.
21. **Can you claim the hidden tests pass?** No. We measured our own 48 scenarios. The organizers have described the kinds of traps they use. Their private cases are unavailable.
22. **What would you improve next?** Repeat measurements under hosted database conditions with authorization, add better explanations for safe no-match answers and verify any official clarification about the two unobservable assertions. Preserve the current safety and approval gates.
