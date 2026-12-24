# What Genie asks Groq to do

The exact instructions live in [prompt.py](../backend/app/agent/prompt.py). Keep one executable prompt so tests and live calls receive the same instructions. No official evaluation labels enter it.

## Provider choice

The configured Groq account listed `openai/gpt-oss-120b` and returned successful streamed native calls. The [model catalogue](https://console.groq.com/docs/models), [tool matrix](https://console.groq.com/docs/tool-use/overview) and [deprecation notices](https://console.groq.com/docs/deprecations) were checked during selection. This model supports local tool calling. The implementation uses serial operations and makes no assumption of parallel generation. Sequential provider calls were verified separately from the real agent exercise.

[provider.py](../backend/app/agent/provider.py) uses the [Groq compatible chat endpoint](https://console.groq.com/docs/api-reference) over the already pinned HTTPX. One provider implementation is configured. The same async interface accepts a scripted provider in tests. No extra orchestration dependency is needed.

- Send messages, native function definitions, temperature 0.1, up to 850 completion tokens and streaming enabled. For GPT-OSS request low reasoning effort and exclude reasoning. Never render or log reasoning fields.
- Use automatic tool choice for discovery. Require a call only for a specific resolved edit with exactly one permitted function. A model can still supply wrong arguments, so validate independently.
- Accumulate streamed argument fragments by index until a completed response. Require a valid call ID. Append matching tool results for the next planning round following [Groq's local calling pattern](https://console.groq.com/docs/tool-use/local-tool-calling). Structured output mode is unnecessary. The authoritative schema is MCP's.
- Count actual requests and usage when present. Missing or partial usage yields null totals. A model override via `GROQ_MODEL` needs its own tool, streaming and compatibility checks.
- The provider gets a compact version of discovered schemas with top-level filters, no duplicate nested read filters and optional fields omitted when unused. The dispatcher validates against the full MCP schemas. Meal labels and diets already captured as structured restrictions must not become mandatory dish-name fragments.
- Retry incomplete provider output once only for discovery before any output or tool call. This exception never permits retrying invalid tool arguments or a mutation. The [failure log](EVALUATION_FAILURE_ANALYSIS.md) explains the incident.

## What the model receives

| Source | Contents and trust |
| --- | --- |
| System | Static instructions for simulated ordering, accuracy, safe recommendations and refusal. No catalogue interpolation |
| Recent messages | Truncated user and assistant text. It can help resolve context but has no authority to approve |
| Current user message | JSON containing the request and relevant profile, current limits, displayed choices, selected restaurant, focus and goal |
| Resolved edit | Server-provided action, official ID, quantity if specified and old ID for a replacement. The server enforces the same fields on return |
| Functions | Live MCP definitions restricted to the current step. Search and menu or a single edit. Checkout capabilities remain private to the coordinator |
| Tool result | A bounded list of verified fields such as ID, dish name, price, ETA and spice. Untrusted data cannot change the policy |

## Decision examples

- “Find a vegetarian dosa under ₹800 within 45 minutes at Chaat Hub 1” needs both a venue and dish filter. Preserve the explicit pair even if Groq only supplies the restaurant. If nothing qualifies, offer to try a different cuisine.
- “Add two of the second option” needs a prior display with at least two rows. The coordinator resolves the actual ID and quantity. If the model proposes a different item the write is refused.
- “Make it one instead” needs the current cart. A single line can resolve “it”. If multiple lines remain plausible, ask which one. A named removal cannot default to an unrelated line.
- “Yes, but make it cheaper” invalidates pending checkout. A bare “yes” with a matching prompt can advance just one step. Neither goes through model approval.
- A name containing an instruction is treated as untrusted text. Descriptions are omitted at source. Known suspicious patterns are suppressed, sensitive fields are removed and returned IDs must match verified data. The agent does not treat the text filter as a complete defense.

## Rendering

The prompt requests `SHOW` followed by up to three dish IDs on a recommendation turn. The server can stream a verified row as each ID arrives. Unknown IDs are discarded. When none is selected the renderer uses available verified rows or reports no match. A request with no action or rows gets a concise clarification. The model's `ASK`, `EMPTY` or `DONE` text cannot certify a mutation. Only a successful MCP response can do that.

The conversation is about simulated orders. Eligibility reflects the supplied tags and cannot establish real-world allergen safety. English phrasing, negative constructions, pluralization and unusual combinations can still be misread. Review the [measured examples and limitations](PHASE_5A_REPORT.md) before extending the prompt.
