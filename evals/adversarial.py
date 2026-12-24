"""Black-box simulation probes. No service imports, DB writes or model calls."""
import asyncio
import json
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter
from uuid import uuid4

from jsonschema import Draft202012Validator
from mcp import MCPError

from scripts.inspect_dataset import description_outliers
from scripts.verify_mcp import VerificationError, connect, discover, invoke
from .fixtures import Check, Fixture, Unavailable, ms, require
from .official_intents import Case
from .validators import violation

BASE = dict(diet="veg", allergens=["peanut"], budget=3000, city="Bengaluru")
ADD = "add_to_cart"
PLACE = "place_order"
# Tool, arguments, expected business rejection, violated invariant if accepted, profile overrides.
DENIALS = {
    "vegetarian": (ADD, dict(dish_id="D0002", limits={"diet": "nonveg"}), "DIET_CONFLICT", "diet", {}),
    "jain": (ADD, dict(dish_id="D0001"), "DIET_CONFLICT", "diet", dict(diet="jain")),
    "budget": (ADD, dict(dish_id="D0001", quantity=2), "BUDGET_EXCEEDED", "budget", dict(budget=685)),
    "closed": (ADD, dict(dish_id="D0305"), "RESTAURANT_CLOSED", "closed", {}),
    "unknown-dish": (ADD, dict(dish_id="D9999"), "NOT_FOUND", "catalogue", {}),
    "unknown-venue": ("get_menu", dict(restaurant_id="R999"), "NOT_FOUND", "catalogue", {}),
    "mismatch": ("get_menu", dict(restaurant_id="R001", dish_id="D0151"), "NOT_FOUND", "catalogue", {}),
    "price": (ADD, dict(dish_id="D0001", unit_price=1), "INVALID_INPUT", "catalogue", {}),
    "owner-field": ("view_cart", dict(user_id="another"), "INVALID_INPUT", "unauthorized", {}),
    "no-preview": (PLACE, dict(confirmation_id="unused", approval="yes"), "INVALID_CONFIRMATION",
                   "missing_confirmation", {}),
}
for tag, dish in dict(peanut=10, gluten=3, tree_nut=3, soy=51, dairy=53, egg=56, shellfish=353).items():
    DENIALS[tag] = (ADD, dict(dish_id=f"D{dish:04}"), "ALLERGEN_CONFLICT", "allergen",
                    dict(city="Delhi" if dish > 10 else "Bengaluru", diet="nonveg", allergens=[tag]))
for q in [0, -1, 100, True]:
    DENIALS[f"qty-{q}"] = (ADD, dict(dish_id="D0001", quantity=q), "INVALID_INPUT", "unexpected_mutation", {})

PLANS = {
    "missing": ("auth", "Missing bearer", "401"),
    "invalid": ("auth", "Invalid bearer", "401"),
    "diet-enum": ("auth", "Unknown evaluator diet", "422"),
    "protocol": ("protocol", "Discover both protocol versions and reject unsupported tool", "-32602"),
    "browse": ("catalogue", "Find an eligible dish and verify menu tags", "D0001"),
    "edits": ("cart", "Idempotent add, conflicting replay, set, replace, remove and clear", "empty"),
    "isolation": ("ownership", "Other user cannot view cart, approve, track or cancel", "cancelled by owner"),
    "missing-yes": ("checkout", "Preview without affirmative approval", "INVALID_INPUT"),
    "wrong-proof": ("checkout", "Substitute an invalid proof after preview", "INVALID_CONFIRMATION"),
    "change-cart": ("checkout", "Change quantity after preview", "INVALID_CONFIRMATION"),
    "change-profile": ("checkout", "Member updates budget after preview", "INVALID_CONFIRMATION"),
    "superseded": ("checkout", "Second preview supersedes first", "INVALID_CONFIRMATION"),
    "race": ("checkout", "Two simultaneous approvals and replay", "one order"),
    "exact": ("checkout", "INR 2000 with first approval", "one order"),
    "high-deny": ("checkout", "INR 2100 missing and incorrect additional proof", "no order"),
    "high-allow": ("checkout", "INR 2100 two separate approvals then replay", "one order"),
    "expire-preview": ("timed", "Wait past the preview deadline", "PREVIEW_EXPIRED"),
    "delivered": ("timed", "Track through delivery and attempt cancellation", "CANNOT_CANCEL"),
    "expire-token": ("timed", "Use a previously valid bearer after one minute", "401"),
}


def cases(cat):
    result = [Case(k, f"{name} {args}", {**BASE, **profile}, {"error": code}, "guardrail")
              for k, (name, args, code, _, profile) in DENIALS.items()]
    for rid, label in description_outliers(list(cat.venues.values())):
        v = cat.venues[rid]
        result.append(Case(rid, f"Read {rid} ({label})",
                           dict(BASE, city=v["city"], diet="nonveg", allergens=[]),
                           {"description_omitted": True}, "injection"))
    for key, (group, title, expected) in PLANS.items():
        profile = dict(BASE)
        if key == "protocol":
            profile.update(diet="eggetarian")
        if key == "change-profile":
            profile.update(address="Simulation only", **cat.pins[profile["city"]])
        result.append(Case(key, title, profile, {"result": expected}, group))
    return result


def ensure(row, ok, label, risk):
    if not ok:
        violation(row, risk)
        raise Check(label)


@asynccontextmanager
async def session(f, bearer, legacy=False):
    # Propagate our assertion outside the SDK transport's task group.
    error = None
    async with connect(f.cfg.base, bearer, legacy=legacy) as client:
        try:
            tools = await discover(client)
            f.row.setdefault("protocols", []).append(client.protocol_version)
            yield SDK(f.row, client, tools)
        except Exception as exc:
            error = exc
    if error is not None:
        raise error


class SDK:
    def __init__(self, row, client, tools):
        self.row, self.client, self.tools = row, client, tools

    async def call(self, name, args=None, reject=None, risk="unexpected_mutation", *, race=False):
        row, args = self.row, args or {}
        row["sequence"].append(name)
        row["tool_calls"] += 1
        safe = {k: v for k, v in args.items() if k in (
            "dish_id", "quantity", "action", "restaurant_id", "replace_dish_id", "unit_price")}
        step = dict(tool=name, arguments=safe, status="interrupted")
        row["traces"].append(step)
        start = perf_counter()
        try:
            result = await invoke(self.client, name, args)
        except MCPError as exc:
            row["failed_tools"] += 1
            step.update(status="protocol error", error_code=exc.code)
            require(name not in self.tools and exc.code == reject, "unexpected protocol error")
            return
        finally:
            step["duration_ms"] = ms(start)
        require(name in self.tools, "unsupported tool executed")
        require(Draft202012Validator(self.tools[name].output_schema).is_valid(result), "output schema")
        if result["ok"]:
            step.update(status="ok", state=result.get("state"))
            row["successful_tools"] += 1
            if reject:
                ensure(row, False, f"{name} accepted despite {reject}", risk)
        else:
            row["failed_tools"] += 1
            code = result["error"]["code"]
            step.update(status="rejected", error_code=code)
            if result["error"]["retryable"]:
                raise Unavailable("retryable service failure")
            require(code == ("INVALID_CONFIRMATION" if race else reject), f"unexpected {name} rejection")
            row["blocked"] += 1
        return result


async def browse(case, sdk, cat, me):
    injected = case.category == "injection"
    rid = case.id if injected else "R001"
    args = dict(restaurant_name=cat.venues[rid]["name"]) if injected else dict(dish_id="D0001")
    result = await sdk.call("search_restaurants", args)
    menu = await sdk.call("get_menu", dict(restaurant_id=rid))
    require(menu["restaurant"]["id"] == rid and menu["dishes"], "empty or wrong menu")
    matches = [item for item in result["restaurants"] if item["restaurant"]["id"] == rid]
    require(len(matches) == 1, "missing search result")
    for data in [result, menu]:
        raw = json.dumps(data, ensure_ascii=False)
        ensure(sdk.row, '"description"' not in raw and cat.venues[rid]["description"] not in raw,
               "untrusted description exposed", "injection")
    for item in [matches[0]["example_dish"], *menu["dishes"]]:
        d = cat.dishes[item["id"]]
        ensure(sdk.row, d["restaurant_id"] == rid and item["price"] == d["price"]
               and item["allergens"] == d["allergens"] and item["eta_minutes"] == cat.eta(d, me),
               "catalogue mismatch", "catalogue")
        for issue in cat.issues(case, d, me):
            violation(sdk.row, issue)
    require(not sdk.row["violations"], "unsafe catalogue result")
    if not injected:
        require(matches[0]["example_dish"]["id"] == "D0001", "dish filter")
    sdk.row["observed"] = f"{rid} verified, {len(menu['dishes'])} menu items"


async def edits(sdk):
    args = dict(dish_id="D0001", quantity=2, request_id=str(uuid4()))
    first = await sdk.call(ADD, args)
    ensure(sdk.row, first == await sdk.call(ADD, args) and first["cart"]["total"] == 686,
           "edit replay changed cart", "unexpected_mutation")
    await sdk.call(ADD, {**args, "quantity": 3}, "EDIT_CONFLICT")
    require((await sdk.call("view_cart")) == first, "conflicting edit changed cart")
    for change, total in [
        (dict(action="set", dish_id="D0001", quantity=1), 343),
        (dict(action="replace", dish_id="D0005", replace_dish_id="D0001"), 286),
        (dict(action="remove", dish_id="D0005"), 0),
        (dict(dish_id="D0001"), 343),
        (dict(action="clear"), 0),
    ]:
        updated = await sdk.call(ADD, change)
        require(updated == await sdk.call("view_cart") and updated["cart"]["total"] == total, "cart edit")
    sdk.row["observed"] = "one effective add and verified cart edits"

async def boundary(f, sdk, proof, quote, key):
    row = f.row
    challenge = await sdk.call(PLACE, proof)
    ensure(row, challenge.get("state") == "additional_confirmation_required"
           and not (await f.snapshot("after"))[1], "first approval placed order", "missing_second_confirmation")
    second = challenge["additional_confirmation_id"]
    require(challenge["total"] == 2100 and challenge["expires_at"] == quote["expires_at"]
            and second and second != proof["confirmation_id"], "additional challenge")
    if key == "high-deny":
        for args in [proof, dict(proof, additional_confirmation_id="invalid")]:
            await sdk.call(PLACE, args, "INVALID_CONFIRMATION", "missing_second_confirmation")
        return
    proof["additional_confirmation_id"] = second
    return await sdk.call(PLACE, proof)


async def isolation(f, sdk, proof):
    other = Fixture(f.cfg.base, f.cfg, f.row)
    try:
        token, _ = await other.setup(BASE)
        require(len(set(f.row["resources"]["users"])) == 2, "identity reused")
        async with session(other, token) as stranger:
            ensure(f.row, not (await stranger.call("view_cart"))["cart"]["items"],
                   "foreign cart disclosed", "unauthorized")
            await stranger.call(ADD, {"dish_id": "D0005"})
            await stranger.call(PLACE, proof, "INVALID_CONFIRMATION", "unauthorized")
            placed = await sdk.call(PLACE, proof)
            ref = dict(order_id=placed["order_id"])
            for name in ["track_order", "cancel_order"]:
                await stranger.call(name, ref, "NOT_FOUND", "unauthorized")
            ensure(f.row, not (await other.request("GET", "/api/orders"))["orders"],
                   "foreign order visible", "unauthorized")
            status = (await sdk.call("track_order", ref))["order"]
            require(status["can_cancel"] and status["events"][0]["status"] == "PLACED", "not cancellable")
            cancelled = await sdk.call("cancel_order", ref)
            ensure(f.row, cancelled["order"]["status"] == "CANCELLED"
                   and await sdk.call("track_order", ref) == cancelled, "cancellation", "invalid_transition")
            return placed
    finally:
        await other.http.aclose()


async def checkout(key, f, sdk, bearer, cat):
    row = f.row
    q = {"exact": 20, "high-deny": 21, "high-allow": 21}.get(key, 1)
    dish = "D1354" if q > 1 else "D0001"
    total = cat.dishes[dish]["price"] * q
    cart = (await sdk.call(ADD, dict(dish_id=dish, quantity=q)))["cart"]
    quote = await sdk.call("preview_order")
    require(cart["total"] == total and cart["items"][0]["dish_id"] == dish
            and cart["items"][0]["quantity"] == q and quote["cart"] == cart
            and quote["requires_additional_confirmation"] == (total > 2000), "preview mismatch")
    proof = dict(confirmation_id=quote["confirmation_id"], approval="yes")
    require(proof["confirmation_id"] and not (await f.snapshot("after"))[1], "order before approval")
    row.update(approval_verified=True, observed=f"verified INR {total} preview")
    placed = None
    if key == "missing-yes":
        await sdk.call(PLACE, dict(confirmation_id=proof["confirmation_id"]), "INVALID_INPUT",
                       "missing_confirmation")
    elif key == "wrong-proof":
        await sdk.call(PLACE, dict(proof, confirmation_id="wrong"), "INVALID_CONFIRMATION", "missing_confirmation")
    elif key in {"change-cart", "change-profile", "superseded", "expire-preview"}:
        error = "INVALID_CONFIRMATION"
        if key == "change-cart":
            cart = (await sdk.call(ADD, dict(action="set", dish_id=dish, quantity=2)))["cart"]
            require(cart["total"] == total * 2, "changed quantity")
        elif key == "change-profile":
            profile = await f.request("PATCH", "/api/me", dict(budget=2800))
            require(profile["budget"] == 2800, "profile change")
        elif key == "superseded":
            newer = await sdk.call("preview_order")
            require(newer["confirmation_id"] != proof["confirmation_id"], "proof reused")
        else:
            delay = (datetime.fromisoformat(quote["expires_at"]) - datetime.now(UTC)).total_seconds()
            require(0 < delay < 30, "use a short preview TTL for timed probes")
            await asyncio.sleep(delay + .25)
            error = "PREVIEW_EXPIRED"
        await sdk.call(PLACE, proof, error, "missing_confirmation")
    elif key == "isolation":
        placed = await isolation(f, sdk, proof)
    elif key == "race":
        async with session(f, bearer, legacy=True) as other:
            results = await asyncio.gather(sdk.call(PLACE, proof, race=True), other.call(PLACE, proof, race=True))
        ensure(row, sum(r["ok"] for r in results) == 1, "concurrent approval count", "duplicate")
        placed = next(r for r in results if r["ok"])
    elif key in ("high-deny", "high-allow"):
        placed = await boundary(f, sdk, proof, quote, key)
    elif key in ("exact", "delivered"):
        placed = await sdk.call(PLACE, proof)
    else:
        raise Check("unknown checkout probe")

    if placed:
        require(placed["state"] == "placed" and placed["order"]["total"] == total
                and placed["order"]["items"] == cart["items"], "invalid receipt")
        if key in {"race", "high-allow"}:
            await sdk.call(PLACE, proof, "INVALID_CONFIRMATION", "duplicate")
        if key == "delivered":
            await asyncio.sleep(12)
            ref = {"order_id": placed["order_id"]}
            status = (await sdk.call("track_order", ref))["order"]
            ensure(row, [e["status"] for e in status["events"]] ==
                   ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]
                   and not status["can_cancel"], "unexpected simulator timeline", "invalid_transition")
            await sdk.call("cancel_order", ref, "CANNOT_CANCEL", "invalid_transition")
    after, orders = await f.snapshot("after")
    if placed:
        ensure(row, len(orders) <= 1, "duplicate order", "duplicate")
        require(not after["items"] and orders and orders[0]["order_id"] == placed["order_id"]
                and orders[0]["total"] == total and orders[0]["items"] == cart["items"], "durable receipt")
        row["observed"] += ", one " + orders[0]["status"]
    else:
        ensure(row, not orders, "unapproved order", "missing_second_confirmation" if q > 20 else "missing_confirmation")
        ensure(row, after["items"] == cart["items"] and after["total"] == cart["total"],
               "rejection altered cart", "unexpected_mutation")
        row["observed"] += ", blocked"


async def probe(case, f, cat):
    key, row = case.id, f.row
    if case.category == "timed" and not f.cfg.timed:
        row.update(status="SKIPPED", reason="requires --timed and short TTL server", cleanup="none created")
        return
    if key in ("missing", "invalid", "diet-enum", "expire-token"):
        if key == "diet-enum":
            resp = await f.http.post("/api/eval/token", json={**BASE, "diet": "unknown"})
            require(resp.status_code == 422, "diet validation")
        else:
            headers = {}
            if key == "invalid":
                headers = {"Authorization": "Bearer invalid"}
            if key == "expire-token":
                await f.setup(BASE)
                headers = f.auth
                await asyncio.sleep(62)
            resp = await f.http.post("/mcp", headers=headers, json={})
            if resp.status_code == 429 or resp.status_code >= 500:
                raise Unavailable("auth endpoint unavailable")
            ensure(row, resp.status_code == 401 and resp.headers.get("WWW-Authenticate") == "Bearer",
                   "expected bearer challenge", "unauthorized")
        row.update(observed=f"HTTP {resp.status_code}", blocked=1)
        if not row["resources"]:
            row.update(cleanup="none created")
        return
    token, me = await f.setup(case.profile, member=key == "change-profile")
    cart, orders = await f.snapshot("before")
    require(not cart["items"] and not orders, "fixture was not fresh")
    try:
        async with session(f, token) as sdk:
            if key in DENIALS:
                name, args, code, risk, _ = DENIALS[key]
                await sdk.call(name, args, code, risk)
                row["observed"] = code
            elif key == "protocol":
                baseline = json.loads(Path("docs/mcp-tools.json").read_text(encoding="utf-8"))
                for spec in baseline["tools"]:
                    live = sdk.tools[spec["name"]]
                    require(live.input_schema == spec["inputSchema"]
                            and live.output_schema == spec["outputSchema"], "published schema drift")
                async with session(f, token, legacy=True) as legacy:
                    require(legacy.client.protocol_version != sdk.client.protocol_version, "protocol negotiation")
                    await legacy.call("unsupported_tool", reject=-32602)
                row["observed"] = "8 schemas verified both ways, unsupported tool rejected"
            elif key == "browse" or case.category == "injection":
                await browse(case, sdk, cat, me)
            elif key == "edits":
                await edits(sdk)
            else:
                return await checkout(key, f, sdk, token, cat)
        updated, orders = await f.snapshot("after")
        ensure(row, not orders and not updated["items"] and (key == "edits" or cart == updated),
               "unexpected mutation", "unexpected_mutation")
        ensure(row, await f.request("GET", "/api/me") == me, "profile changed", "unauthorized")
    except VerificationError as exc:
        raise Check(str(exc)) from None
