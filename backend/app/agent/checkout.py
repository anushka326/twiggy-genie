"""Only a new authenticated, prompt-bound user turn can enter placement."""
import re
from uuid import uuid4

from app.agent import policy
from app.agent.provider import Stop
from app.agent.tools import call


def lines(cart):
    return ", ".join(f"{i['quantity']} × {policy.safe_name(i['name'])} (₹{i['subtotal']})"
                     for i in cart["items"]) or "Empty cart"


def invalidate(work):
    if work.pending or work.state.get("prompt"):
        work.state["stage"] = "PREVIEW_INVALIDATED"
    work.pending = None
    work.state.pop("prompt", None)


def prompt(run, pending, high=False):
    work = run.work
    stage = "AWAITING_ADDITIONAL_APPROVAL" if high else "AWAITING_APPROVAL"
    public = dict(prompt_id=str(uuid4()), stage=stage, expires_at=pending["expires_at"],
                  total=pending["total"], source_event_id=str(work.event_id),
                  profile_version=work.profile["version"])
    work.pending = {**pending, **public}
    work.state.update(stage=stage, prompt=public)
    run.emit("additional_approval_required" if high else "approval_required", public)
    run.outcome = stage.lower()


async def preview(run):
    quote = await call(run, "preview_order", policy.restrict("preview_order", {}, run.work.state))
    cart = quote["cart"]
    run.work.state["stage"] = "PREVIEW_READY"
    run.emit("order_preview", policy.clean(quote))
    prompt(run, dict(confirmation_id=quote["confirmation_id"], expires_at=quote["expires_at"],
                     total=cart["total"]))
    return (f"Simulated checkout at {policy.safe_name(quote['restaurant']['name'])}. "
            f"{lines(cart)}. Total ₹{cart['total']}. Estimated {cart['eta_minutes']} min to "
            f"{quote['destination_summary']}. Expires {quote['expires_at']}. "
            "Do you approve this order?")


async def place(run):
    work = run.work
    pending = work.pending
    second = pending["stage"] == "AWAITING_ADDITIONAL_APPROVAL"
    if (pending["source_event_id"] == str(work.event_id)
            or pending["stage"] != work.state.get("stage")
            or second != ("additional_confirmation_id" in pending)):
        raise Stop("INVALID_CONFIRMATION", "Request a new checkout preview.")
    args = dict(confirmation_id=pending["confirmation_id"], approval="yes")
    if second:
        args["additional_confirmation_id"] = pending["additional_confirmation_id"]
    invalidate(work)
    receipt = await call(run, "place_order", args)
    if receipt["state"] == "additional_confirmation_required":
        if second:
            raise Stop("INVALID_CONFIRMATION", "Request a new checkout preview.")
        prompt(run, dict(confirmation_id=args["confirmation_id"],
                         additional_confirmation_id=receipt["additional_confirmation_id"],
                         total=receipt["total"], expires_at=receipt["expires_at"]), high=True)
        return (f"₹{receipt['total']} exceeds ₹2,000. No order has been placed. "
                "Do you approve this amount a second time?")
    order = receipt["order"]
    work.state.update(stage="ORDER_PLACED", options=[], orders=[
        *work.state.get("orders", [])[-9:], order["order_id"]])
    for key in ("focus", "restaurant", "exact_restaurant_id", "exact_restaurant_name", "pending_question"):
        work.state.pop(key, None)
    run.emit("order_placed", policy.clean(order))
    run.outcome = "placed"
    return f"Simulated order {order['order_id']} placed for ₹{order['total']}. Estimated {order['eta_minutes']} min."


async def track(run, text, cancel):
    orders = run.work.state.get("orders", [])
    requested = re.findall(r"\b[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\b", text)
    if requested:
        if len(requested) != 1 or requested[0] not in orders:
            raise Stop("NOT_FOUND", "I cannot find that order in this conversation.")
        oid = requested[0]
    elif len(orders) == 1 or (orders and re.search(r"\b(?:last|latest)\b", text)):
        oid = orders[-1]
    else:
        return run.ask("Which order from this conversation should I use?")
    name = "cancel_order" if cancel else "track_order"
    order = (await call(run, name, {"order_id": oid}))["order"]
    run.emit("order_status", policy.clean(order))
    run.outcome = "cancelled" if cancel else "tracked"
    eligibility = "Cancellation is available." if order["can_cancel"] else "Cancellation is unavailable."
    return f"Order {oid} is {order['status']}. {eligibility}"
