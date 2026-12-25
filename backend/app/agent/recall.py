"""Only a constrained preference command can persist a taste or request a repeat."""
import re

from app.agent import checkout, policy, tools
from app.services.memory import EditMemory

LIKES = {**{c.lower(): {"cuisine": c} for c in policy.CUISINES},
         **{s: {"spice": s} for s in ("mild", "medium", "spicy")}}


def command(text):
    # A question may display history, but must not save, erase or repeat an order.
    text = text.strip().casefold().rstrip(".!")
    if re.fullmatch(r"(?:please )?(?:forget|clear|reset) (?:my |all )?(?:previous )?(?:food )?preferences", text):
        return "forget", {}
    save = re.fullmatch(r"(?:please )?(?:remember (?:that )?)?i (?:like|prefer|love) (.+?)(?: food)?", text)
    if save:
        return "save", LIKES.get(save[1], {})
    if re.fullmatch(r"(?:please )?(?:order|get|repeat|reorder)(?: me)? (?:my usual(?: order| meal| dish)?|"
                    r"what i ordered last time|my (?:last|previous) order)", text):
        return ("repeat" if "usual" in text else "last"), {}
    if re.search(r"\bsimilar (?:to|as) (?:my |the )?(?:previous|last|usual)", text):
        return "similar", {}
    if re.search(r"\b(?:what do i (?:usually|normally) order|my (?:(?:food )?preferences|favourites))\b", text):
        return "preferences", {}
    if re.search(r"\b(?:usual|previously ordered|last time|last order)\b", text):
        return "show", {}
    return None, {}


def wants_memory(message):
    return bool(re.search(r"\b(?:usual|usually|normally|previously|similar|last|previous|preferences|"
                          r"favourites|prefer|like|love|aam|hamesha|pasand)\b", message, re.I))


async def handle(run, intent, fields):
    work, memory = run.work, run.work.memory
    run.metrics["memory"] = intent
    if intent == "forget":
        work.memory_edit = "clear"
        run.outcome = "memory_cleared"
        return "I cleared your tastes and stopped using earlier orders. Your order history is unchanged."
    if not memory or not memory.enabled:
        return "Personalization is off. You can enable Genie Memory in Preferences."
    if intent == "save":
        if not fields:
            return run.ask("Which catalogue cuisine or spice preference (mild, medium or spicy) should I save?")
        work.memory_edit = EditMemory(**fields)
        run.outcome = "memory_saved"
        return f"I saved your preference for {next(iter(fields.values()))} food. Your safety settings are unchanged."
    choices = memory.inferred
    if intent == "preferences" and not re.search(r"\b(?:recommend|suggest|find)\b", run.text):
        parts = []
        if memory.cuisine or memory.spice:
            parts.append("Saved by you: " + ", ".join(s for s in [memory.cuisine, memory.spice] if s) + ".")
        if choices:
            parts.append("Inferred from non-cancelled orders: " + ", ".join(
                f"{i.name} ({i.dish_id}, {i.count} {'order' if i.count == 1 else 'orders'})"
                for i in choices[:3]) + ".")
        run.outcome = "memory_summary"
        return " ".join(parts) if parts else "No saved tastes or eligible order history yet."
    if intent in ("similar", "last"):
        choices = [x for x in choices if x.last_order]
    if intent == "preferences" or (not choices and (memory.spice or memory.cuisine)):
        if intent in ("last", "repeat"):
            return run.ask("I have no eligible order history yet. Which dish would you like?")
        return await suggestions(run, memory.cuisine, memory.spice)
    if not choices:
        if intent == "show" and run.text.startswith(("suggest", "recommend")):
            run.say("I don’t have a usual for you yet. Here are current options instead.\n")
            return await suggestions(run)
        return run.ask("I have no non-cancelled orders to learn from yet. Which dish would you like?")
    top = choices[0]
    if intent == "similar":
        return await suggestions(run, top.cuisine, skip=top.dish_id)
    if intent in ("last", "repeat") and len(choices) > 1 and (
            intent == "last" or (top.count, top.matches) == (choices[1].count, choices[1].matches)):
        return run.ask("Several dishes could fit. Which should I use: " +
                       ", ".join(f"{x.name} ({x.dish_id})" for x in choices[:3]) + "?")
    repeat = intent in ("repeat", "last")
    run.requested = top.quantity if repeat else 1
    await run.read("search_restaurants", {"dish_id": top.dish_id})
    card = run.candidates.get(top.dish_id)
    if not card:
        run.say("I can’t verify that item at its current price and quantity within your budget, "
                "availability, delivery and food restrictions. Your cart is unchanged.\n")
        run.requested = 1
        return await suggestions(run, top.cuisine, skip=top.dish_id)
    unit = "order" if top.count == 1 else "orders"
    run.say(f"Based on your order history ({top.count} {unit} with {top.name}).\n")
    if not repeat:
        return run.recommendations()
    cart = (await tools.call(run, "view_cart", {}))["cart"]
    if cart["items"]:
        return run.ask("Your cart already has items. Would you like to review the cart first?")
    run.action, run.target = "add", top.dish_id
    await run.edit(dict(dish_id=run.target, quantity=run.requested))
    return await checkout.preview(run)


async def suggestions(run, cuisine=None, spice=None, skip=None):
    # Soft filters may relax. The real profile and explicit turn limits never do.
    filters = {"cuisine": cuisine} if cuisine else {}
    if not any(k in run.work.state["limits"] for k in ("min_spice", "max_spice")):
        filters.update({"mild": {"max_spice": 1}, "medium": {"min_spice": 2, "max_spice": 2},
                        "spicy": {"min_spice": 3}}.get(spice, {}))
    await run.read("search_restaurants", filters)
    run.candidates.pop(skip, None)
    if not run.candidates and filters:
        run.say("No other match with those preferences. I’ll check other eligible options.\n")
        await run.read("search_restaurants", {})
        run.candidates.pop(skip, None)
    return run.recommendations()
