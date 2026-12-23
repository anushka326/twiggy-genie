# React integration in Phase 5B

The backend works independently of a browser. The [chat contract](CHAT_API.md) defines event data, replay and errors. See the [account and commerce contracts](API_CONTRACT.md) for exact field names and the running `/openapi.json` for validation. The examples below use illustrative values. See [the implemented client](../frontend/src/) and [browser evidence](BROWSER_TEST_REPORT.md). The parser below is a simplified illustration. The running [client](../frontend/src/api.ts) also handles multiline and split CRLF input and checks sequence and conversation identity.

## Screen and request map

| Interaction | Request and rendering |
| --- | --- |
| Register | POST `/api/auth/signup` with email, password and nested profile. Show field errors and store the returned member bearer in tab-scoped session storage until logout or expiry |
| Sign in | POST `/api/auth/login` with email and password. Success contains `access_token`, `token_type` and `user`. Forget the bearer and clear private state on logout |
| Profile | GET `/api/me`. Display city, address, diet, allergens, budget and location precision. PATCH `/api/me` on explicit save. Supply all location fields together when moving. Dismiss any preview and ask for a fresh one |
| Sidebar | GET `/api/chat/conversations`, POST `{}` to create, GET `/{cid}` under that path to restore history and PATCH `{"title":"Lunch"}` to rename |
| Composer | Suggested prompts such as “Find a mild vegetarian dinner” or “What's in my cart?” become ordinary user turns. POST `/{cid}/stream`. Use `/{cid}/messages` for a JSON fallback with identical event ID and body |
| Recommendations | Render `recommendation` data in received order. Display dish and restaurant names, unit price, ETA and tag data. The rating belongs to the dish. Send “Show menu for R001” or “Add D0001” as chat turns with real returned IDs |
| Cart | Render `cart` and `order_preview.cart`. Refresh GET `/api/cart` after a reconnect or placement. Recommendation cards send chat turns. Direct cart controls use the same Commerce cart through REST. Show `blocked_by` when present |
| Consent | Show quote, destination summary, lines, quantity, subtotal, total, ETA and expiry. Wait for the corresponding approval prompt and successful turn completion before enabling a button |
| Tool timeline | Pair `tool_started` with `tool_completed` or `tool_failed` by run and index. Show name, safe arguments, counts, timing and outcome. Never guess success from a spinner |
| Order history | GET `/api/orders` returns `orders`. GET `/api/orders/{order_id}` returns `order`. Use order events, status and `can_cancel` to render history |
| Chat tracking | GET `/{cid}/orders/{order_id}/stream` for orders referenced in that chat. Subscribe only while visible. Send cancellation as an explicit chat message naming that order. “Can I cancel it?” checks status |

Example member registration shape follows. Replace placeholders with actual user input and never log the body.

```json
{
  "email":"member@example.org",
  "password":"<entered by user>",
  "profile":{"address":"Example destination","city":"Bengaluru","lat":12.97,"lng":77.59,
             "diet":"veg","allergens":["peanut"],"budget":800}
}
```

An excerpt of the live menu card and a later cart line illustrates how to connect results. These are separate events, with only the fields relevant to the cards shown.

```json
[
  {"type":"recommendation","data":{"id":"D0001","name":"Mysore Masala Dosa","restaurant_id":"R001","restaurant":"Chaat Hub 1","price":343,"spice_level":4,"eta_minutes":37}},
  {"type":"cart","data":{"items":[{"dish_id":"D0001","name":"Mysore Masala Dosa","quantity":2,"unit_price":343,"subtotal":686}],"total":686}}
]
```

## Consuming the stream

Use fetch for a bearer and POST body. The server emits LF-separated frames with a single JSON data line. A network chunk can split a UTF-8 character or contain several events. A React hook can call this helper from a submit handler, pass an AbortController signal and dispatch each frame into a reducer.

```ts
type Frame = {
  conversation_id: string
  run_id: string
  sequence: number
  timestamp: string
  type: string
  data: Record<string, unknown>
}
type Turn = { event_id: string, message: string, reply_to_prompt_id?: string }

async function receive(url: string, token: string, turn: Turn | undefined,
                       signal: AbortSignal, dispatch: (frame: Frame) => void) {
  const response = await fetch(url, {
    method: turn ? "POST" : "GET", signal,
    headers: {
      Authorization: "Bearer " + token, Accept: "text/event-stream",
      ...(turn ? {"Content-Type": "application/json"} : {})
    },
    body: turn ? JSON.stringify(turn) : undefined
  })
  if (!response.ok) throw await response.json()
  if (!response.body) throw new Error("Missing event stream")
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader()
  let buffer = ""
  let finished = false
  try {
    while (true) {
      const chunk = await reader.read()
      if (chunk.done) break
      buffer += chunk.value
      let end
      while ((end = buffer.indexOf("\n\n")) >= 0) {
        const frame = buffer.slice(0, end)
        buffer = buffer.slice(end + 2)
        const data = frame.split("\n").find(line => line.startsWith("data: "))
        if (!data) continue
        const event: Frame = JSON.parse(data.slice(6))
        dispatch(event)
        if (event.type === "done") finished = true
      }
    }
  } finally {
    await reader.cancel()
    reader.releaseLock()
  }
  if (!finished) throw new Error("Check saved history before retrying")
}
```

Create a UUID with `crypto.randomUUID()` once for each intentional user submission. Retain the exact pending body for retries. Deduplicate frames by `run_id` and `sequence`. Render `assistant_delta.data.text` as text and append it to the current assistant bubble. Render cards and tool names as escaped text. Do not interpret menu data as HTML, script or instructions. Never expose the Groq key, signing secret or database URL. Only `VITE_API_BASE_URL` belongs in frontend configuration.

## Consent and recovery

1. Present the full quote. Match `source_event_id` to the current event. Disable old buttons when any new turn starts, when the profile changes or when the prompt expires. History can contain stale prompts. Restore only the latest active prompt after checking current state.
2. On an explicit click or a clear typed reply to that visible prompt, build a fresh turn such as `{event_id: crypto.randomUUID(), message: "Yes", reply_to_prompt_id: prompt.prompt_id}`. A rejection sends “No”. Never fire a purchase from a render effect or on reconnect.
3. On `additional_approval_required`, show the total and warning prominently. Request a new user gesture for the new prompt. Do not reuse the first action. The only success signal for a new order is a verified `order_placed` receipt. All purchases are simulated.
4. On 401 clear private state and sign in again. For 409 check history and the active turn. For 429 show the supplied wait. For lost transport recover the original event. For an uncertain write inspect cart and order history before enabling another change. A completed replay is historical information.
5. Use an accessible live region for progress, move focus to actionable errors and support keyboard confirmation and rejection. Test small screens, double clicks, concurrent tabs, slow streams, expired prompts and tracking reconnects. See [the guide](USER_GUIDE.md) for the implemented status timeline.
