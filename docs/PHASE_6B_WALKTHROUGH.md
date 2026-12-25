# Explaining Phase 6B in a technical interview

Start with the [six-minute demonstration](DEMO_WALKTHROUGH.md). Show a real tool trace, the cart and a receipt. Open another chat and ask for the same dish. This makes the difference between conversational context, a saved preference and a purchase visible.

## 1. What Genie remembers

A conversation holds references like “the second one”. A member's preference record holds selected cuisine and spice. The database can count past purchases across chats. Current profile restrictions govern every new purchase. These sources have different purposes.

```mermaid
flowchart LR
    Login[Verified user] --> Query[Owner scoped query]
    Login --> Profile[Current safety profile]
    Tastes[Saved cuisine and spice] --> Query
    Orders[Non-cancelled receipts after cutoff] --> Query
    Query --> Rank[Count then matches then recency then ID]
    Rank --> Panel[Genie Memory]
    Rank --> Agent[Repeat candidate]
    Profile --> Check[MCP eligibility]
    Agent --> Check
```

One receipt counts once for each dish, even if it contained ten servings. The latest quantity is kept separately. Ties on frequency and taste produce a question before a repeat. A stable last-seen time and ID keep the display consistent. Exact IDs and simple counts make SQL sufficient. See [the full formula](PREFERENCE_MEMORY.md).

## 2. What happens on “Order my usual”

```mermaid
flowchart TD
    Request[Authenticated turn] --> Choice{Clear leader and enabled?}
    Choice -->|No| Ask[Explain or clarify]
    Choice -->|Yes| Search[search_restaurants with current limits]
    Search --> Eligible{Available and eligible?}
    Eligible -->|No| Alternatives[Offer checked alternatives]
    Eligible -->|Yes| Cart[view_cart]
    Cart --> Empty{Cart empty?}
    Empty -->|No| Ask
    Empty -->|Yes| Add[add_to_cart]
    Add --> Preview[preview_order]
    Preview --> First{Valid approval?}
    First -->|No| Stop[No placement]
    First -->|Yes| Place[place_order]
    Place --> High{Additional approval required?}
    High -->|No| Receipt[One simulated receipt]
    High -->|Yes| Second{Fresh second approval?}
    Second -->|No| Stop
    Second -->|Yes| Again[place_order with both proofs]
    Again --> Receipt
```

Read the verified price and ETA on the preview. If the current restaurant is closed, the person has a new allergy or the quantity no longer fits the budget, Genie leaves the cart alone. A prompt ID lets the browser refer to the review on screen. Private confirmation proofs stay server-side in chat.

## 3. Voice is another way to type

```mermaid
flowchart LR
    Tap[Tap microphone] --> ASR[Browser recognition]
    ASR --> Draft[Editable draft]
    ASR -->|Unavailable| Type[Type instead]
    Type --> Draft
    Draft -->|Cancel or erase| End[No request]
    Draft -->|User submits| Chat[Authenticated chat]
    Chat --> Rules[Validate action and limits]
    Rules --> MCP[Real MCP client]
    MCP --> Reply[Verified response]
    Reply -->|User presses Speak| Reader[Browser synthesis]
```

The browser may use an online recognizer. Only submitted text reaches Twiggy. Playback is opt-in and reads sanitized response text. Neither a spoken word nor the language selector grants approval. The [voice guide](VOICE_ORDERING.md) separates mock evidence from hardware checks.

## 4. Mixed-language decisions

```mermaid
flowchart TD
    Input[English or mixed text] --> Norm[Normalize working copy]
    Norm --> Check{Recognized action?}
    Check -->|Exact assent| ID[Verify current prompt and expiry]
    Check -->|Negative or unclear edit| Halt[Stop or clarify]
    Check -->|Single line change| Cart[Read live cart]
    Check -->|Simple search| Filters[Apply filters]
    Check -->|Other discovery| Model[Groq proposes a read]
    Model --> Filters
    ID --> Validator[Server validates permission]
    Cart --> Validator
    Filters --> Validator
    Validator --> MCP[Authenticated MCP]
    MCP --> Output[Original names and facts with language guidance]
```

`Ek aur add karo` increments one item. `Quantity do kar do` sets two. `Haan lekin pehle badlo` cannot authorize anything. The same profile checks apply to typed, dictated and mixed-language input.

## 5. Busy provider

```mermaid
flowchart TD
    Start[User turn] --> Need{Needs model?}
    Need -->|No| Rules[Supported deterministic route]
    Need -->|Yes| Wait{Cooldown active?}
    Wait -->|Yes| Busy[Show wait and Discover]
    Wait -->|No| Request[Ask Groq]
    Request -->|Long retry delay| Pause[Store monotonic deadline]
    Pause --> Busy
    Request -->|Transient before output| Retry[At most one retry]
    Retry --> Result{Valid answer?}
    Result -->|No| Limited[Verified empty or filter recovery if eligible]
    Limited -->|Unresolved| Error[Explain and stop]
    Limited -->|Known filters| Rules
    Request -->|Valid proposal| Validate[Validate tool and arguments]
    Result -->|Yes| Validate
    Rules --> MCP[MCP or account service]
    Validate --> MCP
    MCP -->|Uncertain write| Reconcile[Check cart and orders]
```

A shared pause avoids spending more requests during an active limit. Manual ordering remains usable. A direct filtered search is reported as a deterministic recovery. Groq remains the only configured model. ID 23 recovered after retry. ID 37 used this direct search. See [evidence](PROVIDER_RELIABILITY.md).

## 6. Time and appetite

```mermaid
flowchart LR
    Clock[India clock] --> Slot[Breakfast lunch snacks or dinner]
    Slot --> Chip[Display a question]
    Chip -->|Click| Meal[Requested meal]
    Typed[Explicit other meal] --> Meal
    Meal --> Search[Search real catalogue terms]
    Search --> Filter[Open venue and current constraints]
    Filter --> Cards[Verified cards or clear no match]
```

The browser spends no model quota while showing prompts. The clock changes a suggestion. It never changes a profile. The [bonus report](BONUS_FEATURES_REPORT.md) explains the decision to defer shared links and weather so the team can verify hosting and physical speech before submission.

## Interview practice

| Question | Short answer |
| --- | --- |
| 1. How is G2 different from chat history? | A new conversation can rank owned receipts without replaying earlier messages. |
| 2. What is the source of truth for an inferred usual? | The owner’s non-cancelled orders and order items after the learning cutoff. |
| 3. Why include PLACED? | Placement is a committed simulated order. A subsequent cancellation removes it from future counts. |
| 4. Does a party order count as ten visits? | No. Frequency counts receipt lines per dish. Latest quantity drives a repeat. |
| 5. What breaks ties? | Cuisine and spice matches, then newest occurrence and dish ID for display. Ask before repeating equally plausible leaders. |
| 6. Why avoid embeddings? | Exact catalogue IDs support trustworthy joins, deterministic counts and deletion boundaries. |
| 7. How does clearing work? | Remove saved tastes and advance a database timestamp. Earlier receipts remain in Orders. |
| 8. Can I request someone else’s memory? | There is no owner argument. The server derives it from a verified bearer. |
| 9. Can saved text override instructions? | The write schema admits known taste values only. Raw preferences never become system instructions. |
| 10. What if a member changes their diet? | Search, the edit and checkout use current eligibility. A remembered line can fail. |
| 11. What protects a partially filled cart? | A repeat checks the actual cart and asks before proceeding if occupied. Commerce revalidates writes. |
| 12. Why does a high-value flow call placement twice? | The first call issues a distinct challenge. Only the second valid approval can create a receipt. |
| 13. Does ₹2,000 trigger it? | No. The total must exceed ₹2,000. |
| 14. How do you avoid accidental Hinglish approval? | Require the whole affirmative phrase and a matching live public prompt ID on an authenticated turn. |
| 15. How does Hindi speech reach the model? | The browser produces an editable draft. Only submitted text enters chat. Some turns need no model. |
| 16. Is recognition offline? | That depends on the browser and its vendor. The app stores no raw microphone audio. |
| 17. Can the speaker read a tool secret? | Playback consumes sanitized assistant text only. It ignores raw events and removes identifiers. |
| 18. Why use a monotonic timer? | A running cooldown should survive wall-clock adjustments. An HTTP date is converted to a duration first. |
| 19. Will a retry duplicate an order? | The planner cannot place orders. Uncertain writes stop. Preview consumption and idempotency guard duplicate actions. |
| 20. How can the UI remain useful during an outage? | Discover, cart, order history and supported deterministic commands still reach commerce. |
| 21. What happens with two workers? | Each has its own cooldown. Shared quota coordination is needed before scaling. |
| 22. Why use India time on a laptop overseas? | The dataset’s delivery cities are in India. The chip uses Asia/Kolkata explicitly. |
| 23. How can you prove a real integration? | Compare a trace, the database-backed cart, an authenticated independent MCP client and the resulting receipt. |
| 24. Why is ID 5 under review? | Its ₹400 ceiling prevents a ₹2,000-plus order. A separate valid account tests that threshold. |
| 25. Why leave out group links? | Participant identity, policy conflicts, revocation and checkout ownership need independent design and race tests. |
| 26. What is the biggest release uncertainty? | Real-host streaming, HTTPS speech and stable provider quota still need rehearsal. |
