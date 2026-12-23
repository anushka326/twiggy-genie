# Connect an external MCP client

Use a development database. The local backend runs REST and the official MCP server together. Every fresh evaluator token creates a distinct profile. The live verifiers and Inspector can write simulated orders to the configured database. Pytest uses temporary schemas and rollback.

## 1. Start the server on Windows

From the repository root, for an already seeded Phase 3 workspace, stop any old local server in its own terminal first. Keep the private `.env`. No migration, new credentials or LLM key is needed. For a new clone follow the [initial setup](../README.md#run-the-backend-on-windows).

```powershell
$py = ".\backend\.venv\Scripts\python.exe"
& $py -m pip install -r backend/requirements.txt
& $py -m pip check
& $py -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --no-access-log
```

In a second PowerShell window run

```powershell
Invoke-RestMethod http://localhost:8000/health
Invoke-RestMethod http://localhost:8000/ready
```

Expect `ok` and `ready`. Leave the first process running. Use `http://localhost:8000/mcp` exactly. No additional prefix, slash, separate port or SSE URL is needed.

## 2. Get a private bearer

The [official evaluator flow](API_CONTRACT.md#1-official-requirements) accepts a profile without signup. This example keeps the returned token in a variable. Skip this step when using the automatic verifier or Inspector launcher, which each request their own fresh credentials.

```powershell
$base = "http://localhost:8000"
$body = @{
  diet = "veg"
  allergens = @("peanut")
  city = "Bengaluru"
  budget = 500
} | ConvertTo-Json
$auth = Invoke-RestMethod -Uri "$base/api/eval/token" -Method Post -ContentType "application/json" -Body $body
$headers = @{ Authorization = "Bearer $($auth.token)" }
Invoke-RestMethod -Uri "$base/api/auth/me" -Headers $headers | Select-Object kind
```

The only response field is `token`. Members use the `access_token` returned by signup or login. An MCP client must send one `Authorization: Bearer <token>` header on each request. Keep the token out of chat, command arguments, exported traces and screenshots. Refreshing an evaluator token creates a new identity with an empty cart. The default lifetime is 30 minutes. No OAuth metadata, dynamic registration, browser login or refresh grant is provided. A client that only supports interactive OAuth may need different integration work. No commercial assistant has been tested.

## 3. Run the independent Python check

```powershell
$py = ".\backend\.venv\Scripts\python.exe"
& $py -X utf8 scripts/verify_mcp.py --simulate
```

The [verifier](../scripts/verify_mcp.py) obtains two fresh evaluators with an ₹800 cap. It uses [the official client](https://github.com/modelcontextprotocol/python-sdk) through [connect](../backend/app/mcp/client.py) over real HTTP. It checks names, schemas, content parity, discovery, catalogue data, unsafe requests, two independent carts, checkout, concurrent replay, tracking, cancellation and ownership. Expect one cancelled simulated order for A and none for B. Its explicit yes is scripted test input. A failed check exits nonzero. If a timeout occurs after a write, check the resulting state before trying again.

Once an approved public test deployment exists, append `--base-url https://your-test-host.example` with the actual trusted HTTPS origin. Omit `/mcp` because the client adds it. Plain HTTP is accepted only on loopback. Set the public Host explicitly in `MCP_ALLOWED_HOSTS` and the intended browser origins in `ALLOWED_WEB_ORIGIN` before a deployment. Native clients may omit Origin. No public deployment is part of this phase.

## 4. Use the official Inspector

The [official launch command](https://github.com/modelcontextprotocol/inspector) is `npx @modelcontextprotocol/inspector`. For the tested release use `npx.cmd @modelcontextprotocol/inspector@2.20.0` with a compatible Node. Inspector 2.20.0 declares `^22.23.4 || ^24.22.1 || >=26.12.1`. This machine's Node 26.2.0 is below the 26.x minimum. npm 11.13.0 can fetch a compatible temporary Windows x64 runtime without changing global Node or adding a project dependency.

### Recommended Windows x64 session

Use the [local launcher](../scripts/inspect_mcp.mjs) to keep the header out of the editable Inspector catalog. The launcher loads the official web entry point using the two pinned packages. It requests a fresh ₹500 evaluator, privately configures Streamable HTTP and the Authorization header and starts a read-only server configuration. Tools can still modify the simulated cart and orders. The launcher is specific to this npx package layout.

```powershell
node.exe --version
npm.cmd --version
npx.cmd --prefer-offline --yes --package=node-win-x64@26.12.1 --package=@modelcontextprotocol/inspector@2.20.0 -- node scripts/inspect_mcp.mjs
```

A warning about the parent npm process's Node version may appear during initial download. Keep the [Inspector web security defaults](https://github.com/modelcontextprotocol/inspector/blob/main/clients/web/README.md) enabled. Use the local address from the terminal, normally `http://127.0.0.1:6274`. The Inspector may display its own private access token. Keep the terminal off-screen during a walkthrough. Never expose the Inspector, proxy, browser debugging interface or its access credentials to the internet.

### Walkthrough in Inspector 2.20.0

1. Start the backend, then run the recommended npx command in a second terminal. It launches Inspector and prepares one evaluator. Keep that process running.
2. Open the local web interface from Inspector's banner if the browser did not open automatically. Choose **Servers**. With the launcher, steps 3–5 are already configured. For manual entry see the caution below.
3. In manual mode choose **Add Servers → + Add manually**, type `twiggy` for Server ID and select **streamable-http** in Transport.
4. Enter `http://localhost:8000/mcp` in URL and choose **Add**. Verify the displayed URL and **Streamable HTTP** label.
5. In manual mode open that server's **Settings → Custom Headers → + Add Header**. Key is `Authorization`. Value is `Bearer <token>` with the evaluator token from step 2 of this guide and a single space after Bearer. Close Settings. Configure the header before connecting. Leave OAuth settings alone.
6. Use the server's connection switch. Expect **Connected** and the negotiated protocol. Under the default initialization mode, the Protocol panel includes `notifications/initialized`.
7. Open **Tools**. Inspector normally requests `tools/list` on connection. Reconnect if the list is stale.
8. Verify **Tools (8)** and the [eight names](MCP_TOOLS.md#input-and-result-guide). For each operation select the tool, choose **Edit as JSON**, replace the whole arguments object and click **Execute Tool**. Inspect **Results**. Check `ok` and `state` before proceeding.
9. Run `search_restaurants` with `{"query":"Dosa","dish_id":"D0001"}`. Check R001 and the ₹343 price.
10. Run `get_menu` with `{"restaurant_id":"R001","dish_id":"D0001"}`. Check the vegetarian Mysore Masala Dosa and its allergen tags.
11. Run `add_to_cart` with `{"dish_id":"D0001"}` **once**. An extra click attempts another addition.
12. Run `view_cart` with `{}`. Confirm one line at ₹343 and the ₹500 cap.
13. Run `preview_order` with `{}`. Show the items, total, estimated minutes, destination summary and deadline. Keep the returned ID private. If the user declines, stop.
14. Only after explicit approval of this simulated purchase, run `place_order` with `{"confirmation_id":"<returned-preview-id>","approval":"yes"}`. Confirm `state:"placed"`. Pass `{"order_id":"<returned-UUID>"}` to `track_order` and then `cancel_order` before preparation starts. Disconnect and use Ctrl+C to stop Inspector.

**Manual entry caution.** The editable catalog persisted a dummy custom header during testing, even with the memory secret store selected. Prefer the read-only launcher for real tokens. For a manual exercise use only short-lived simulation credentials, a private disposable catalog outside the repository and a local unshared machine. Remove the custom header afterward. Keep the catalog and browser history private. Do not export a live session. To start a blank local exercise with the compatible runtime, use

```powershell
$env:MCP_INSPECTOR_SECRET_STORE = "memory"
$env:MCP_STORAGE_DIR = Join-Path $env:TEMP ("twiggy-ui-" + [guid]::NewGuid())
$env:MCP_CATALOG_PATH = Join-Path $env:MCP_STORAGE_DIR "catalog.json"
npx.cmd --prefer-offline --yes --package=node-win-x64@26.12.1 --package=@modelcontextprotocol/inspector@2.20.0 -- mcp-inspector --web
```

### Boundary examples

With the ₹500 profile an attempted D0010 must return `ALLERGEN_CONFLICT`. Two D0001 units cost ₹686 and must fail the budget check. For the high-value case use a fresh Bengaluru vegetarian profile with a ₹3,000 budget and D1354 at ₹100. Quantity 20 takes one approval. Quantity 21 returns a challenge on the first yes. Ask again and use the second [placement payload](MCP_TOOLS.md#5-secure-order-confirmation). The original preview deadline still applies.

## 5. Troubleshooting

| Observation | Action |
| --- | --- |
| Browser GET gives 401, or an authenticated GET gives 405 | Use a Streamable HTTP client that posts to the exact path and sends the bearer each time |
| 401 after a successful call | Check expiration, duplicate Authorization headers and token kind. A new evaluator requires a new cart |
| 403 or 421 | Check the supplied Origin or Host against the configured allowlists. Keep DNS rebinding protection enabled |
| Browser blocks a direct cross-origin request | Use the Inspector backend or a server-side client. Additional protocol headers in direct browser requests may need separate CORS configuration |
| 406 or rejected content type | Use JSON POST and advertise `application/json, text/event-stream`. Let the SDK set protocol headers |
| 429 or 503 | Respect Retry-After or check database readiness. Reconcile uncertain writes before retrying |
| Missing confirmation or expired ID | Preview the current cart again and obtain fresh approval |
| No cancellation possible | The simulator may have reached PREPARING. Inspect the current order and events |
