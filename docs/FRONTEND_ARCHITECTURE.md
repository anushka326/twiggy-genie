# Twiggy Genie web architecture

The [official brief](../PROBLEM_STATEMENT.md) defines the Commerce, MCP and Genie boundary. The routes below are application choices. The client is a React SPA built with Vite, TypeScript, Tailwind and small reusable components. React Router selects pages, TanStack Query coordinates cached reads, native Fetch handles JSON and streaming, and Lucide supplies icons. No new runtime service is required.

## 1. Components and ownership

```mermaid
flowchart LR
    Router[React Router] --> Public[Landing, account and MCP hub]
    Router --> Guard[Member boundary]
    Guard --> Shell[Shared shell and cart]
    Shell --> Chat[Genie workspace]
    Shell --> Browse[Discover and menu]
    Shell --> Orders[History and tracking]
    Shell --> Profile[Preferences]
    Chat --> API[Typed Fetch client]
    Browse --> Query[TanStack Query]
    Orders --> Query
    Profile --> Query
    Query --> API
    API --> Server[FastAPI]
    Server --> Agent[Genie coordinator]
    Agent --> MCP[Authenticated MCP]
    MCP --> Services[Commerce and guardrails]
    Server --> Services
    Services --> DB[(PostgreSQL)]
```

| Browser route | Responsibility |
| --- | --- |
| `/` | Public story, example prompt, three steps and developer link |
| `/login`, `/signup` | Normal member credentials and two-step signup with mandatory profile |
| `/mcp` | Public developer guide on the **web origin**. The MCP transport lives on the **API origin** |
| `/chat`, `/chat/:cid` | New workspace and stored conversations, MCP traces, recommendations and approval |
| `/discover`, `/restaurant/:id` | City-scoped REST search and one menu |
| `/profile` | Saved profile, coordinate entry and optional browser geolocation |
| `/orders`, `/orders/:orderId` | Paginated order history, timeline and cancellation |

See [source files](../frontend/src/). `main.tsx` owns navigation, the query client, authentication boundary and lazy routes. `Shell.tsx` coordinates the cart and drawers. `Chat.tsx` handles conversation identity, ordering and stream lifecycle. `ChatParts.tsx` isolates approval checks and traces. `types.ts` models the wire contract, `state.ts` shares queries and `api.ts` handles transport. Pages share native dialogs, buttons, loaders and errors in `ui.tsx`. A route boundary provides reload recovery. Keeping these controls small avoided adding another UI runtime or motion library.

## 2. Authentication

```mermaid
sequenceDiagram
    participant U as Member
    participant W as Web client
    participant A as Account API
    U->>W: Email and password
    opt New account
        U->>W: City, coordinates, address, diet, exclusions and budget
    end
    W->>A: POST signup with profile or POST login
    A-->>W: Member bearer and identity
    W->>W: Save for this tab and clear previous cache
    W->>A: GET profile with bearer
    A-->>W: Authenticated preferences
    W-->>U: Protected workspace
    U->>W: Log out or receive a 401
    W->>W: Clear session and private query data
```

The backend requires a complete profile at registration. The first step holds account input in component memory. The second submits the combined body. There is no name field or refresh-token endpoint. The tab's `sessionStorage` holds the access token and last conversation ID across reloads. Logout and unauthorized responses clear them. A production security review should address script compromise, token lifetime and content security policy. See [security considerations](SECURITY_DESIGN.md).

## 3. Streaming and conversations

```mermaid
sequenceDiagram
    participant U as User
    participant R as Thread
    participant A as Chat API
    participant M as MCP
    U->>R: Send prompt
    R->>A: Authenticated POST stream with event UUID
    A-->>R: message_started
    A-->>R: tool_started
    A->>M: Validated operation
    M-->>A: Structured result
    A-->>R: tool_completed or tool_failed
    A-->>R: Cards, text, approval or error
    A-->>R: metrics and done
    R->>A: Reload saved history
    R-->>U: Persisted answer and actions
```

Fetch supports both the bearer header and POST body. The parser handles split UTF-8, multiple frames per read, multiline data, CRLF, duplicate sequence numbers and missing completion. It rejects run changes, gaps and wrong conversation IDs. The thread appends genuine text deltas. It never fabricates an incremental typing effect. Only actual tool events display an operation. The elapsed counter measures the active request. API online reflects `/health` only.

The route key isolates each thread. An AbortController releases an obsolete subscription. The backend may finish a disconnected turn. Reload history before attempting another action. Merge the temporary message and durable run by event UUID, then sort by server sequence. The first user message can create a conversation. Sidebar pagination uses offsets and older messages use an exclusive sequence cursor. The backend supports rename only.

## 4. One cart

```mermaid
flowchart TD
    Card[Genie recommendation] --> Turn[Chat turn]
    Turn --> MCP[Genie uses MCP]
    Menu[Menu and quantity controls] --> REST[Authenticated REST edit]
    MCP --> Rules[Shared Commerce transaction]
    REST --> Rules
    Rules -->|successful response| Cache[One cart query]
    Rules -->|conflict| Explain[Explain and refresh]
    External[External client or another tab] --> Refresh[Focus, periodic or manual refresh]
    Refresh --> Cache
    Cache --> Rail[Desktop panel]
    Cache --> Drawer[Responsive drawer]
    Cache --> Check[Check version before approval]
```

Browse reads at most twelve restaurants at a time and requests a single menu. Search is debounced by 320 ms. Members change their delivery city through Preferences. Saving clears inactive catalogue queries and refreshes active ones. The server orders the complete eligible set before paging. Saved suggestions hide obsolete estimates after profile changes. The [image registry](../frontend/src/imagery.ts) uses exact dish and diet matching with separate venue covers.

Search filters narrow the eligible catalogue. Dietary checks always run in Commerce. The shared cart uses server quantities, effective budget, ETA, subtotal and total. Remaining budget is the difference between two server amounts. A 45-second background refresh while active plus focus and manual refresh discover external changes. A restaurant switch requires clearing the current cart explicitly.

## 5. Checkout

```mermaid
flowchart TD
    Review[Review order] --> Request[Send checkout turn]
    Request --> Quote[Show server quote and expiry]
    Quote --> Check{Current prompt, cart and profile?}
    Check -->|no| Fresh[Request another preview]
    Check -->|yes| User[Wait for explicit approval]
    User --> First[Fresh event replying to public prompt]
    First --> Decision{Server result}
    Decision -->|placed| Receipt[Render actual order]
    Decision -->|above 2000| Warn[New prompt and high-value warning]
    Warn --> Second[Wait for another user decision]
    Second --> Confirm[Distinct event replying to new prompt]
    Confirm --> Receipt
    Decision -->|rejected| Fresh
```

The application posts checkout turns through chat. It does not call the REST placement route. The client checks the current history stage, prompt event, quote, profile version, cart version, total, blocked status and expiry before attaching `reply_to_prompt_id`. A typed affirmative follows the same mechanism as the button. A synchronous send lock guards double clicks. The backend also reserves the event and consumes the private proof atomically. Exactly ₹2,000 follows ordinary consent. Only a new server challenge opens the second dialog. Never retry an uncertain purchase automatically.

## 6. Tracking

```mermaid
flowchart LR
    Receipt[Receipt in active chat] --> SSE[Authenticated status subscription]
    SSE --> Track[track_order through MCP]
    Detail[Order details] --> Poll[Bounded GET status]
    SSE -->|interrupted or timed out| Poll
    Track --> Lifecycle[Persisted lifecycle]
    Poll --> Lifecycle
    Lifecycle --> Timeline[Actual status and timestamps]
    Timeline -->|terminal| Stop[Stop updates]
    Timeline -->|eligible and user confirms| Cancel[POST cancellation]
    Cancel --> Lifecycle
```

The chat subscription is bounded by the server. Its fallback and the detail page use ten-second reads with a cap of 24 query updates. A read error stops automatic polling until a user refreshes. Closing the component cleans up subscriptions. The history status filter applies to its current ten-order page. Progress only reflects events returned by the server.

## Production preparation

Run the production build with `VITE_API_BASE_URL` set to the separate HTTPS backend origin. Only public configuration is bundled. Without it, production defaults to the browser origin, which requires a correctly configured reverse proxy and distinct handling for the developer page. Prefer separate origins. Configure the backend's `ALLOWED_WEB_ORIGIN` and `MCP_ALLOWED_HOSTS` for the approved hosts. [SPA rewrites](../frontend/vercel.json) allow direct navigation on a static host. No public deployment was performed.
