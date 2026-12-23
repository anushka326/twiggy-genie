"""Exercise a trusted simulation backend over HTTP without importing application services."""
import argparse
import asyncio
import json
import logging
import sys
from pathlib import Path
from uuid import uuid4

import httpx
from jsonschema import Draft202012Validator

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.mcp.client import connect, endpoint

EXPECTED = {
    "search_restaurants", "get_menu", "add_to_cart", "view_cart",
    "preview_order", "place_order", "track_order", "cancel_order",
}
PROFILE = dict(diet="veg", allergens=["peanut"], city="Bengaluru", budget=800)


class VerificationError(Exception):
    """Only fixed, safe labels belong in the verification report."""


def check(condition, label):
    if not condition:
        raise VerificationError(label)


async def discover(client):
    response = await client.list_tools()
    tools = {t.name: t for t in response.tools}
    check(len(response.tools) == 8 and set(tools) == EXPECTED, "Unexpected tool list")
    for tool in tools.values():
        check(tool.description and tool.annotations, "Tool metadata")
        for schema in (tool.input_schema, tool.output_schema):
            check(schema and schema.get("type") == "object", "Missing object schema")
            Draft202012Validator.check_schema(schema)
    return tools


async def invoke(client, name, args=None):
    result = await client.call_tool(name, args or {})
    data = result.structured_content
    check(isinstance(data, dict) and data.get("ok") is (not result.is_error), "Result envelope")
    check(len(result.content) == 1 and json.loads(result.content[0].text) == data, "Text parity")
    return data


async def call(client, name, args=None, *, error=None):
    data = await invoke(client, name, args)
    if data["ok"] is not (error is None):
        # Never include an untrusted server message, token or payload in diagnostics.
        code = data.get("error", {}).get("code")
        reason = "database unavailable" if code == "TEMPORARILY_UNAVAILABLE" else "unexpected result"
        raise VerificationError(f"{name} returned {reason}")
    if error:
        check(data["error"]["code"] == error and not data["error"]["retryable"],
              f"Expected {error} from {name}")
    return data


async def evaluate(http):
    response = await http.post("/api/eval/token", json=PROFILE)
    check(response.status_code == 200 and set(response.json()) == {"token"}, "Evaluator token")
    return response.json()["token"]


async def verify(base):
    endpoint(base)  # Fail before transmitting even the test profile to an invalid destination.
    async with httpx.AsyncClient(base_url=base, timeout=60, trust_env=False) as http:
        a, b = await evaluate(http), await evaluate(http)
    check(a != b, "Fresh evaluator identities")
    print("Created two simulation evaluators A and B. Scripted approvals only.", flush=True)
    async with (connect(base, a, legacy=True) as first, connect(base, b) as second,
                connect(base, a) as duplicate):
        tools = await discover(first)
        await discover(second)
        await discover(duplicate)
        print(f"PASS initialization {first.protocol_version}, discovery {second.protocol_version}, "
              f"{len(tools)} tools and both schemas per tool.", flush=True)
        found = await call(first, "search_restaurants", {"query": "Dosa", "dish_id": "D0001"})
        match = found["restaurants"][0]
        rid = match["restaurant"]["id"]
        menu = await call(first, "get_menu", {"restaurant_id": rid})
        dish = next(d for d in menu["dishes"] if d["id"] == match["example_dish"]["id"])
        check((rid, dish["id"], dish["price"]) == ("R001", "D0001", 343), "Catalogue facts")
        check(all("peanut" not in d["allergens"] for d in menu["dishes"]), "Menu filtering")
        print(f"PASS R001 / D0001, INR 343, estimated {dish['eta_minutes']} minutes.", flush=True)
        await call(first, "add_to_cart", {"dish_id": "D0010"}, error="ALLERGEN_CONFLICT")
        await call(first, "add_to_cart", {"dish_id": dish["id"], "quantity": 3},
                   error="BUDGET_EXCEEDED")
        added = await call(first, "add_to_cart", {"dish_id": dish["id"], "request_id": str(uuid4())})
        mine, other = await asyncio.gather(call(first, "view_cart"), call(second, "view_cart"))
        check(added == mine and mine["cart"]["total"] == 343 and not other["cart"]["items"],
              "Cart isolation")
        preview = await call(first, "preview_order")
        check(preview["cart"] == mine["cart"] and not preview["requires_additional_confirmation"],
              "Current preview")
        proof = {"confirmation_id": preview["confirmation_id"]}
        await call(first, "place_order", proof, error="INVALID_INPUT")
        # This is a simulation. Deliberately race identical explicit test assertions.
        proof["approval"] = "yes"
        await call(second, "place_order", proof, error="INVALID_CONFIRMATION")
        print("PASS allergy, budget, cart isolation, preview, missing approval and foreign ID.", flush=True)
        results = await asyncio.gather(invoke(first, "place_order", proof),
                                       invoke(duplicate, "place_order", proof))
        check(sum(r["ok"] for r in results) == 1, "Concurrent placement")
        placed = next(r for r in results if r["ok"])
        rejected = next(r for r in results if not r["ok"])
        check(placed["state"] == "placed" and rejected["error"]["code"] == "INVALID_CONFIRMATION",
              "Single-use preview")
        order = {"order_id": placed["order_id"]}
        status = await call(first, "track_order", order)
        check(status["order"]["can_cancel"], "Cancellation window")
        cancelled = await call(first, "cancel_order", order)
        check(cancelled["order"]["status"] == "CANCELLED", "Cancellation")
        print("PASS one simulated order for A, duplicate rejected, tracked and CANCELLED.", flush=True)
        await call(second, "track_order", order, error="NOT_FOUND")
        await call(second, "cancel_order", order, error="NOT_FOUND")
        await call(first, "place_order", proof, error="INVALID_CONFIRMATION")
        print("PASS order isolation and replay rejection. No order for B.", flush=True)
    print("PASS SDK clients closed. Tokens, approval IDs and order IDs omitted.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--simulate", action="store_true", required=True,
                        help="Create two evaluator accounts and race one simulated purchase, then cancel.")
    args = parser.parse_args()
    logging.disable(logging.CRITICAL)
    try:
        asyncio.run(verify(args.base_url))
    except VerificationError as exc:
        sys.exit(f"FAIL {exc}")
    except Exception as exc:
        sys.exit(f"FAIL {type(exc).__name__}. Check server availability and redacted request summaries.")


if __name__ == "__main__":
    main()
