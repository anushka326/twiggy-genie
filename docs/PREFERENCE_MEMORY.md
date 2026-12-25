# Genie Memory

G2 in [the brief](../PROBLEM_STATEMENT.md) asks for preference memory from past orders. This project chooses account-level SQL ranking and two optional taste fields. An open chat is useful for “make it two”. A previous chat is unnecessary for “order my usual”.

## What survives a login

- **Saved by you** means one cuisine from the eight catalogue categories and one of mild, medium or spicy. Preferences → Genie Memory updates these immediately. Select No preference to remove one. Recognized statements such as `I prefer South Indian food` and `Remember that I like spicy food` write the same typed values. Unknown values prompt for clarification. Free text never becomes a stored instruction.
- **Inferred** means a dish appeared in this account’s placed, non-cancelled simulated orders. Placement creates an authoritative receipt. We count it immediately so the user can try another chat before delivery. Cancellation removes its contribution on the next read. Cart edits, previews, rejected requests and conversational mentions have zero weight.
- **Safety** comes from the current authenticated profile and any tighter conversation constraints. No history or taste can change diet, allergy, budget or address. The inference list is historical and can include dishes that are no longer safe. It is never an eligibility list.

## Storage and privacy

[Migration 0004](../backend/migrations/versions/0004_food_memory.py) follows `0003_chat`. Its only new table is `twiggy.food_memory`. The primary key indexes the cascading user foreign key. It holds `enabled`, nullable `cuisine` and `spice`, `learn_after` and `updated_at`. No existing purchase rows are changed. Downgrading drops those settings and cutoffs. Prefer rolling back the application while retaining the table. The isolated upgrade, downgrade to 0003, second upgrade and seed comparison passed. Development received only the verified forward migration.

The bearer identifies the owner. Conversation startup loads an owner snapshot only for relevant wording. A memory turn saves its change with the completed run. Concurrent saves lock the owner row. The model receives neither a bulk order history nor saved preference instructions. Memory turns are excluded from the recent model transcript. Signed-in history still shows earlier messages. Logout clears the member cache.

| Account operation | Result |
| --- | --- |
| GET `/api/me/memory` | Defaults to enabled, blank tastes, no invented history. Returns `enabled, cuisine, spice, updated_at, inferred` |
| PATCH same path | A nonempty subset, for example `{"spice":null,"cuisine":"Healthy"}` or `{"enabled":false}`. Unknown keys, unsupported values and null enabled are rejected |
| DELETE same path or `Forget my previous food preferences.` | Clears both explicit fields and moves the cutoff to database time. Returns or reports cleared memory. Orders, chat history, profile and cart survive |

Each enabled-state transition also moves the cutoff. Turning personalization off pauses explicit tastes and hides inference. Turning it back on retains explicit settings but excludes orders made before or during the pause. Only placements strictly after the cutoff count. Clearing while off also removes saved tastes. Existing chat messages and previews are separate records.

## Ranking, in order

[The service](../backend/app/services/memory.py) filters by owner, status and cutoff **before** window functions. A dish has one line per order. Count orders containing the ID, independent of quantity. Select its latest quantity and timestamp by descending placement time, then descending order ID. Mark every line of the most recent order.

`matches = 1[cuisine matches] + 1[spice band matches]`. Spice levels 0–1 are mild, 2 medium and 3–5 spicy. Missing preferences score zero. Sort by `(-count, -matches, -latest_timestamp, dish_id)`. This is lexicographic, so two orders outrank a single match. Return the first five plus all latest-order lines. Each carries `dish_id, name, cuisine, count, quantity, latest, last_order, matches`. The panel displays up to five. Stable IDs disambiguate identical names. SQL works with exact receipts and a small catalogue, with no embeddings or external storage.

## From suggestion to checkout

1. `What do I normally order?` distinguishes saved tastes and historical counts. `Show my usual` checks one current serving without editing. `Recommend something similar to my previous order` uses a latest dish’s cuisine and excludes that ID. A broader search can relax a soft taste, never a safety filter.
2. `Order my usual` considers the leader. One receipt is sufficient. A tie on count and matches prompts for a dish even though recency gives a stable display order. `Get me what I ordered last time` uses the last receipt and asks if it has several lines. No history means a question. An existing cart is left alone.
3. [Recall](../backend/app/agent/recall.py) calls `search_restaurants` with the dish ID, current restrictions and a per-unit cap for multiple servings. It checks current opening status, price, ETA and tags. If no match survives, it explains the possible constraints and searches for eligible alternatives. Empty results do not identify a single cause reliably.
4. For an eligible repeat, `view_cart` precedes `add_to_cart` and `preview_order`. These operations reuse the normal commerce policy. The preview shows today’s amount and estimate. A fresh prompt-bound yes is required, with a different second prompt above ₹2,000. A failed checkout can leave a verified item in the shared cart. Check it before retrying.

Evidence includes [ten memory tests](../backend/tests/test_memory.py), [live loopback checks](../evals/bonus.py) and the [Chrome scenario](../frontend/tests/browser/phase6b.spec.ts).
