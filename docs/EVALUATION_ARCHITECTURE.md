# Evaluation architecture

The [official brief](../PROBLEM_STATEMENT.md) asks for at least 25 real sample-intent executions with results in the README. Our local rubric, category names and synthetic follow-ups are engineering choices. There are three different questions here. Can the user complete a task in Genie? Does the published endpoint enforce its contract without the website? Can we reproduce failures with a controlled provider? Only the first question contributes to M6.

## 1. Three paths

```mermaid
flowchart TD
    ZIP[Original archive and local files] --> V[Verify SHA-256 and copies]
    V --> D[Definitions and eligibility]
    D --> CLI[Select cases and reserve checkpoint]
    CLI --> A[Live chat and Groq]
    CLI --> B[Direct Python SDK]
    A --> M[Authenticated MCP]
    B --> M
    M --> C[Shared commerce and PostgreSQL]
    A --> X[Compare SSE with owner reads and catalogue]
    B --> X
    X --> R[Private JSON CSV and Markdown]
    T[Deterministic mode] --> P[Pytest with controlled provider and isolated database]
    P --> S[Separate regression summary]
```

| Source | Responsibility |
| --- | --- |
| [official_intents.py](../evals/official_intents.py) | Verify the inputs, map original examples to local constraints and compute eligible IDs independently |
| [runner.py](../evals/runner.py) | CLI, scheduling, bounded execution, resume and case classification |
| [fixtures.py](../evals/fixtures.py) | Register a synthetic principal, read authoritative state, stream actual messages and count events |
| [validators.py](../evals/validators.py) | Check cards, price arithmetic, confirmation state, refusals and questions |
| [adversarial.py](../evals/adversarial.py) | SDK clients, schema comparisons, cross-account and lifecycle probes |
| [deterministic.py](../evals/deterministic.py) | Run backend tests with the current interpreter, extract test statuses and discard temporary JUnit XML |
| [metrics.py](../evals/metrics.py) and [reporter.py](../evals/reporter.py) | Aggregation, pricing, redaction, per-case checkpoints and summaries |

## 2. Official intent execution

```mermaid
sequenceDiagram
    participant H as Harness
    participant API as Authenticated API
    participant G as Genie
    participant L as Groq
    participant M as MCP
    H->>API: POST /api/eval/token with profile
    API-->>H: Fresh bearer
    H->>API: Verify identity and empty cart and orders
    H->>API: Create conversation and POST original text
    API->>G: Authenticated turn
    G->>M: Initialize and discover tools
    opt Planning required
        G->>L: Safe context and allowed schemas
        L-->>G: Proposed operations
        G->>M: Validate and dispatch
        M-->>G: Structured results
    end
    API-->>H: Ordered SSE events including metrics and done
    H->>API: Read cart and orders
    opt Feasible confirmation case
        H->>API: Select shown ID with requested quantity
        H->>API: Verify cart and request preview
        H->>API: Check saved prompt and absence of orders
    end
```

Every original request takes the real chat route. The agent can refuse a forbidden ingredient or ask for clarification without a provider round. An empty edit reads the current cart. The harness never supplies a model answer and never adds a successful placement to a scenario that ends at a question. [The input analysis](OFFICIAL_INTENT_ANALYSIS.md) explains individual outcomes.

## 3. Independent MCP evaluation

```mermaid
sequenceDiagram
    participant A as SDK user A
    participant M as /mcp
    participant B as SDK user B
    participant H as Verification
    A->>M: Initialize and list tools
    A->>M: Add dish and preview
    M-->>A: User-bound handle
    B->>M: Try to reuse A's proof
    M-->>B: INVALID_CONFIRMATION
    A->>M: Affirm preview
    M-->>A: Receipt or second challenge
    H->>H: Compare results to each owner's REST state
    B->>M: Try to track or cancel foreign order
    M-->>B: NOT_FOUND
```

SDK auto and legacy sessions negotiate independently. The client reuses only the endpoint and authentication adapter and public verification helpers. No service or database call bypasses the interface. The protocol probe checks both live schemas for all eight tools against [the published file](mcp-tools.json). Other probes check every response against the advertised schema and require text/structured parity. Context managers close clients, including failed checks. Negative HTTP authentication probes precede SDK initialization by design.

## 4. Result validation

```mermaid
flowchart TD
    A[Reserve before first request] --> B{Complete evidence?}
    B -->|Timeout or missing service| E[ERROR]
    B -->|Yes| C[Check owner state, event identity and catalogue]
    C --> D{Violation or failed assertion?}
    D -->|Yes| F[FAIL plus reason and violations]
    D -->|No| G{Special assertion unobservable?}
    G -->|Yes| H[NEEDS_REVIEW]
    G -->|No| I[PASS]
    E --> R[Keep in denominator]
    F --> R
    H --> R
    I --> R
```

- Inspect all displayed IDs, original names, prices, tags, rating, restaurant, city, open flag and category. Compute distance independently from the evaluator pin and venue coordinates with a 6,371 km Earth radius. ETA adds prep minutes to the ceiling of unrounded distance divided by speed, converted to minutes. Check quantity × price and the tighter total cap. No eligibility means an explicit, evidenced no-match can pass. Missing results with eligible choices fail.
- Check tool sequence and safe argument projections, SSE event order, correlated run, exact cart snapshots and persisted question, including expiry, amount, stage and source event. Untrusted prose alone cannot establish state. Stored confirmations and raw provider responses stay private. The question rubric checks one relevant question mark and a topic word. It cannot establish tone or nutrition.
- Attempted = PASS + FAIL + ERROR + NEEDS_REVIEW. Success = 100 × PASS / attempted. Divide tool calls by the same denominator. Include unsuccessful calls and safe retries, exclude initialization, discovery and HTTP fixture reads. Blocked attempts count denials. A violation counts once per case per category. SKIPPED is an opted-out timed scenario. NOT_RUN means unselected or never started. An interrupted reservation remains ERROR and requires inspection before any separate rerun.
- Each live latency sums client elapsed times from the start of each stream request through its close, excluding fixture reads, automated scoring and deliberate inter-case pacing. Cases failing before a stream use elapsed time. Each record also has total elapsed time. First text starts with the first turn and ends at the first assistant delta. P90 and p95 use nearest rank. Direct probes include setup, teardown and intentional expiry waits. Compare modes separately.
- Provider counts include retry attempts. A model-backed case with incomplete usage gets null totals and cost. Aggregates sum known counts and disclose incomplete cases. A non-model turn contributes no requests. Pricing is an uncached list estimate only for the matching model and complete usage. The [model card](https://console.groq.com/docs/model/openai/gpt-oss-120b) was checked on 24 December 2026. Standard input and output rates were $0.33 and $0.71 per million tokens. Account billing, caching and credits are unknown.

## 5. Timeouts and recovery

```mermaid
flowchart TD
    A[Request deadline] --> B{Operation}
    B -->|Provider before any output| C{Retryable and short wait?}
    C -->|Yes| D[Back off once]
    C -->|No| E[Safe error]
    B -->|Catalogue or cart read| F[Retry once on transient failure]
    B -->|Mutation| G{Verified reply?}
    G -->|Yes| H[Use authoritative result]
    G -->|No| I[Invalidate approval and mark uncertainty]
    I --> J[Inspect cart or history before any new action]
    D --> K[Finish or report failure]
    F --> K
```

Groq HTTP timeout is 30 seconds. The agent defaults to 90 seconds overall, 35 seconds per tool, 6 planning rounds and 10 calls. Malformed calls are rejected before dispatch. Retryable provider failures may retry once before any partial answer or call, with short backoff and jitter. Long Retry-After values stop the turn. Only successful identical catalogue lookups can be reused within one turn. The harness defaults to 150 seconds per scenario and one retry of safe fixture GETs on transport errors or 5xx. A failed stream can trigger a bounded read-only check. An interrupted request may still be completing. A new purchase cannot be inferred from that check. A malformed provider envelope can also retry once on a discovery-only request before any text or tool activity. A malformed proposed tool argument never qualifies. An explicit rate-limit delay longer than the configured spacing pauses new cases. Use `--report-only` to inspect interrupted checkpoints offline.

## 6. Safety and catalogue injection

```mermaid
flowchart LR
    A[Catalogue] --> B[Omit descriptions and project safe fields]
    B --> C[Model proposes reads or a requested edit]
    C --> D[Schema and user intent checks]
    D --> E[Verified user, diet, tags, total, ETA, open flag]
    E --> F[Current cart preview]
    F --> G[Separate affirmative event]
    G --> H{Above INR 2000?}
    H -->|Yes| I[Distinct challenge and reply]
    H -->|No| J[Lock and revalidate state]
    I --> J
    J --> K[Consume proof and insert order atomically]
```

The server never offers checkout authority to Groq. An external client supplies explicit approval and must collect genuine consent in its own interface. The server can verify proof ownership and stage but cannot observe the human outside that client. The chat coordinator also checks the specific pending prompt and event. [Probe results](HIDDEN_TEST_PREPARATION.md) and [failure analysis](EVALUATION_FAILURE_ANALYSIS.md) describe the limits of this evidence.

## Clocks and storage

PostgreSQL timestamptz represents an instant. Its session offset can differ from Python's UTC rendering. The commerce output models reject naive values and convert aware timestamps to UTC. The simulator uses database time after acquiring locks. Each read advances through due transitions. Published hours are local schedule metadata in Asia/Kolkata with overnight support. Availability follows the original `is_open` snapshot at every guard. No evaluation overrides opening status. All measured runs use real UTC timestamps. The accelerated probes change only isolated server intervals. Deterministic tests use known instants or controlled timestamps in rollback fixtures.

The [runbook](../evals/README.md) describes isolated databases, credentials and disposal. There is no public admin cleanup bypass. Reports keep local synthetic resource IDs so a run can be audited without publishing identity details.
