// Windows convenience launcher for the pinned npx pair in MCP_CLIENT_SETUP.md.
// The editable Inspector catalog can persist Custom Headers as plain text.
import { mkdtempSync } from "node:fs";
import { createRequire } from "node:module";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { pathToFileURL } from "node:url";

async function launch() {
  const packages = createRequire(process.execPath);
  const manifest = packages.resolve("@modelcontextprotocol/inspector/package.json");
  const inspector = packages(manifest);
  if (inspector.version !== "2.20.0") throw new Error("Unexpected Inspector version");
  const entry = join(dirname(manifest), inspector.bin["mcp-inspector"]);
  const base = "http://localhost:8000";
  const response = await fetch(base + "/api/eval/token", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ diet: "veg", city: "Bengaluru", allergens: ["peanut"], budget: 500 }),
    redirect: "error",
    signal: AbortSignal.timeout(60000),
  });
  if (!response.ok) throw new Error("Evaluator setup failed");
  const { token } = await response.json();
  if (!token) throw new Error("No bearer");
  console.log("Created one local evaluator. Close Inspector with Ctrl+C after testing.");
  Object.assign(process.env, {
    HOST: "127.0.0.1",
    MCP_INSPECTOR_SECRET_STORE: "memory",
    MCP_STORAGE_DIR: mkdtempSync(join(tmpdir(), "twiggy-inspector-")),
  });
  // Only the already-running process sees this header. No child command or config file.
  process.argv = [
    process.execPath, entry, "--web", "--transport", "http", "--server-url", base + "/mcp",
    "--header", "Authorization: Bearer " + token,
  ];
  await import(pathToFileURL(entry).href);
}

launch().catch(() => {
  console.error("Check local API readiness, port availability and the pinned npx command.");
  process.exitCode = 1;
});
