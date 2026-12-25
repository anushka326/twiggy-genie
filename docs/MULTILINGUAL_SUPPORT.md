# Mixed-language ordering and meal suggestions

The brief lists Hinglish and time-of-day or weather suggestions as bonuses. The text adapter, clock boundaries and phrase coverage are project choices.

## Interpreting a turn

[language.py](../backend/app/agent/language.py) normalizes a working copy. It recognizes common Hindi filler, quantities, rupees, ETA, spice, dietary and allergen words, limited Devanagari vocabulary and digits. It preserves original catalogue names, IDs and prices in responses. Examples include `bina doodh` for a dairy exclusion, `ek aur` to increment and `quantity do` to set two. A single eligible cart line is required for these shortcuts. Other cases prompt for a dish.

Exact action patterns can invoke cart inspection, memory, preview, tracking or cancellation. A negative stops checkout. An unclear edit or a question such as `Order cancel karo?` requests clarification. `Haan` or `हाँ` can only acknowledge the current prompt when submitted with its public reply identifier by the authenticated account. Questions, qualifications and indirect statements grant no authority. Above ₹2,000 the second prompt has a new ID. Tracking uses orders associated with the current chat. Other orders remain in Orders.

For simple searches, typed constraints go directly through MCP. Open-ended discovery still uses the configured model with the original request and protected tool definitions. Responses combine Hinglish guidance with server-rendered facts. Some refusals, receipts and clarifications remain in English. This is partial language coverage, especially for Devanagari, regional spellings and compound instructions. Type a clearer request or use the menu when needed. No translation service is required.

## A clock supplies a question

[meals.ts](../frontend/src/meals.ts) uses `Intl.DateTimeFormat` in Asia/Kolkata for the supported cities. Change `mealHours` to adjust the cutoffs. The greeting checks each minute. Display costs zero model calls.

| Local time | Prompt on the chip | Search terms tried in order |
| --- | --- | --- |
| 05:00–11:59 | Find a quick breakfast. | idli, upma, paratha |
| 12:00–15:59 | Show filling lunch options. | thali, rice, bowl |
| 16:00–18:59 | Show spicy evening snacks. | chaat, vada pav, bhel |
| 19:00–04:59 | Find dinner within 30 minutes. | dal, biryani, paneer |

Only a click or explicit prompt runs a search. Quick uses ETA sorting, other meals use rating. The first nonempty eligible term wins. If all miss, the response labels broader alternatives under the same safety constraints. These are category heuristics, with no nutritional or restaurant service-hour guarantees. An explicit different meal overrides the clock. Saved tastes and the usual are separate optional chips. The catalogue’s current open flag and all profile, budget, ETA and allergen filters still apply.

## Verification outside the 40 examples

[Backend tests](../backend/tests/test_multilingual.py) passed 22 language cases including paraphrases, Devanagari, seven negative or ambiguous consent inputs and both high-value stages. Five more test explicit meals, current dietary restrictions, closed venue exclusion, budgets and memory precedence. [Frontend tests](../frontend/tests/voice.test.tsx) cover eight clock boundaries. The [local live pilot](../evals/bonus.py) used two Groq requests and one actual MCP call for `Mujhe Mysore Masala Dosa dikhao`, with the named catalogue dish returned. Saved tastes, retrieval, two confirmations, tracking and cancellation were also exercised against the running server without model calls. See [personal test prompts](MANUAL_TESTING_GUIDE.md#k-memory-language-and-speech).
