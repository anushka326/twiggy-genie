"""Only this module crosses the shopping boundary. Use live SDK schemas in both directions."""
import asyncio
import json
import random
import time
from contextlib import asynccontextmanager

from jsonschema import Draft202012Validator

from app.agent.policy import CUISINES, clean
from app.agent.provider import Stop
from app.mcp.client import connect

OFFICIAL = frozenset({"search_restaurants", "get_menu", "add_to_cart", "view_cart",
                      "preview_order", "place_order", "track_order", "cancel_order"})
READS = frozenset({"search_restaurants", "get_menu", "view_cart"})
COORDINATED = OFFICIAL - READS - {"add_to_cart"}
RESTRICTIONS = {"ALLERGEN_CONFLICT", "DIET_CONFLICT", "BUDGET_EXCEEDED", "RESTAURANT_CLOSED",
                "UNKNOWN_ALLERGEN", "SPICE_CONFLICT", "ETA_EXCEEDED", "INVALID_CONFIRMATION",
                "PREVIEW_CHANGED", "PREVIEW_EXPIRED", "MIXED_RESTAURANTS"}


def definitions(tools, allowed):
    """Inline local refs for function calling, retaining the authoritative original separately."""
    def inline(value, defs):
        if isinstance(value, list):
            return [inline(v, defs) for v in value]
        if not isinstance(value, dict):
            return value
        if "$ref" in value:
            value = {**defs[value["$ref"].split("/")[-1]], **value}
        # Offer omission for optional filters. The SDK still validates the complete
        # original schema, including nullable alternatives and all bounds.
        choices = value.get("anyOf", [])
        if len(choices) == 2 and choices[1] == {"type": "null"}:
            return inline(choices[0], defs)
        return {k: inline(v, defs) for k, v in value.items()
                if k not in ("$defs", "$ref", "title", "default", "description")}

    result = []
    for name, tool in tools.items():
        if name in allowed and name in OFFICIAL - COORDINATED:
            schema = tool.input_schema
            params = inline(schema, schema.get("$defs", {}))
            if name in ("search_restaurants", "get_menu"):
                # The same six filters are already exposed as top-level fields.
                fields = params["properties"]
                nested = fields.get("limits", {}).get("properties", {})
                if nested and nested.keys() <= fields.keys():
                    del fields["limits"]
            if name == "add_to_cart":
                # Groq uses the merged form properties. Retain variant validation at dispatch.
                params.pop("anyOf", None)
                params["additionalProperties"] = False
                params["description"] = "dish_id required except for clear. Clear takes only action."
            result.append(dict(type="function", function=dict(
                name=name, description=tool.description, parameters=params)))
    return result


async def pause(attempt, delay=None):
    if delay is not None and delay > 5:
        return False
    await asyncio.sleep(max(delay or 0, 0.2 * 2**attempt) + random.uniform(0, 0.1))
    return True


@asynccontextmanager
async def session(config, token):
    failure = None
    try:
        async with connect(config.agent_origin, token) as client:
            listing = await client.list_tools()
            tools = {t.name: t for t in listing.tools}
            # Keep application exceptions out of the SDK transport task group.
            # Otherwise a domain refusal becomes a nested ExceptionGroup on exit.
            try:
                if set(tools) != OFFICIAL or len(listing.tools) != len(OFFICIAL) or listing.next_cursor:
                    raise Stop("MCP_CONTRACT", "The ordering tools changed. Please try again later.")
                yield client, tools
            except Exception as exc:
                failure = exc
    except (Stop, asyncio.CancelledError, TimeoutError):
        raise
    except Exception:
        raise Stop("MCP_UNAVAILABLE", "Cannot reach the ordering service.", True) from None
    if failure is not None:
        raise failure


def validate(tools, name, args):
    if name not in tools or name not in OFFICIAL:
        raise Stop("UNKNOWN_TOOL", "Genie cannot use that operation.")
    if not isinstance(args, dict) or not Draft202012Validator(tools[name].input_schema).is_valid(args):
        raise Stop("INVALID_ARGUMENTS", "Please clarify the item, quantity or requested filter.")


def public_args(args):
    safe = {k: v for k, v in clean(args).items() if k in (
        "action", "quantity", "dish_id", "replace_dish_id", "restaurant_id", "sort", "limit",
        "max_total", "max_price", "max_eta_minutes", "min_spice", "max_spice", "min_rating",
        "diet", "veg_only", "open_only", "is_open", "exclude_allergens", "limits")}
    if args.get("cuisine") in CUISINES:
        safe["cuisine"] = args["cuisine"]
    return safe


async def call(run, name, args):
    validate(run.tools, name, args)
    metrics = run.metrics
    for attempt in range(2):
        if metrics["tool_calls"] >= run.config.agent_max_tool_calls:
            raise Stop("TOOL_LIMIT", "I reached the tool limit. Please narrow the request.")
        metrics["tool_calls"] += 1
        trace = dict(tool=name, arguments=public_args(args), index=metrics["tool_calls"])
        run.emit("tool_started", {**trace, "status": "started"})
        start = time.monotonic()
        error = None
        try:
            async with asyncio.timeout(run.config.agent_tool_timeout):
                response = await run.client.call_tool(name, args)
            payload = response.structured_content
            if (not isinstance(payload, dict) or payload.get("ok") is not (not response.is_error)
                    or not Draft202012Validator(run.tools[name].output_schema).is_valid(payload)):
                raise ValueError
            if response.is_error:
                failure = payload["error"]
                error = Stop(failure["code"], clean(failure["message"]), failure["retryable"])
            else:
                summary = {}
                if "cart" in payload:
                    summary.update(total=payload["cart"]["total"], lines=len(payload["cart"]["items"]))
                if "order" in payload:
                    summary["status"] = payload["order"]["status"]
                for key in ("restaurants", "dishes"):
                    if key in payload:
                        summary[key] = len(payload[key])
                if "state" in payload:
                    summary["state"] = payload["state"]
                trace.update(status="completed", result=summary)
        except (asyncio.CancelledError, TimeoutError) as exc:
            error = Stop("MCP_TIMEOUT", "The ordering service took too long.", True)
            if isinstance(exc, asyncio.CancelledError):
                raise
        except Exception:
            error = Stop("MCP_UNAVAILABLE", "The ordering result could not be verified.", True)
        finally:
            trace["duration_ms"] = round(1000 * (time.monotonic() - start), 1)
            if error:
                if name not in READS and name != "track_order" and error.retryable:
                    run.work.state["uncertain"] = name
                    error = Stop("MUTATION_UNCERTAIN", "The change may have succeeded. Check your cart "
                                 "or order history before attempting another change.")
                trace.update(status="failed", error_code=error.code)
                metrics["failed_tools"] += 1
                run.emit("tool_failed", trace)
            else:
                metrics["successful_tools"] += 1
                run.emit("tool_completed", trace)
            metrics["tools"].append(trace)
        if error is None:
            return payload
        if name in READS and error.retryable and not attempt:
            metrics["retries"] = metrics.get("retries", 0) + 1
            await pause(attempt)
            continue
        raise error


def parse(call):
    try:
        if len(call.arguments) > 6000:
            raise ValueError
        args = json.loads(call.arguments)
        if not isinstance(args, dict):
            raise ValueError
        return args
    except (ValueError, TypeError, RecursionError):
        raise Stop("INVALID_ARGUMENTS", "Genie could not parse that request safely.") from None
