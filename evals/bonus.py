"""Opt-in loopback checks, independent of the official scores. Prints aggregate facts only."""
import argparse
from uuid import uuid4

import httpx

MEMORY = "/api/me/memory"
ORDERS = "/api/orders"
CHATS = "/api/chat/conversations"


def check(condition, what):
    if not condition:
        raise RuntimeError(what)


def member(client):
    login = dict(email=uuid4().hex + "@example.org", password=uuid4().hex)
    profile = dict(city="Bengaluru", lat=12.9716, lng=77.5946, address="Simulation only",
                   diet="nonveg", budget=3000, allergens=[])
    session = client.post("/api/auth/signup", json=dict(profile=profile, **login))
    session.raise_for_status()
    client.headers["Authorization"] = "Bearer " + session.json()["access_token"]
    return login


def turn(client, message, conversation=None, prompt=None):
    if not conversation:
        conversation = client.post(CHATS, json={}).json()["conversation_id"]
    result = client.post(f"{CHATS}/{conversation}/messages",
                         json=dict(event_id=str(uuid4()), message=message, reply_to_prompt_id=prompt))
    check(result.is_success, "chat unavailable")
    data = result.json()
    metrics = data["metrics"]
    print(metrics["outcome"], "MCP", metrics["tool_calls"], "model requests", metrics["llm_requests"],
          "retries", metrics["retries"])
    return data


def order(client, dish, count=1):
    client.post("/api/cart/items", json=dict(dish_id=dish, quantity=count)).raise_for_status()
    preview = client.post(ORDERS + "/preview", json={}).json()
    body = dict(confirmation_id=preview["confirmation_id"], approval="yes")
    result = client.post(ORDERS, json=body).json()
    if result["state"] == "additional_confirmation_required":
        body.update(additional_confirmation_id=result["additional_confirmation_id"])
        result = client.post(ORDERS, json=body).json()
    return result["order_id"]


def meals(client):
    client.patch("/api/me", json=dict(diet="veg", allergens=["peanut"], budget=400)).raise_for_status()
    for prompt in ("Find a quick breakfast.", "Show filling lunch options.",
                   "Show spicy evening snacks.", "Find dinner within 30 minutes."):
        answer = turn(client, prompt)
        metrics = answer["metrics"]
        check(metrics["successful_tools"] and not metrics["llm_requests"], "meal route")
        cards = answer["state"]["options"]
        check(cards, "empty meal")
        for card in cards:
            check(card["veg_type"] == "veg" and "peanut" not in card["allergens"]
                  and card["price"] <= 400, "meal profile")
            if metrics["meal"] == "dinner":
                check(card["eta_minutes"] <= 30, "dinner ETA")
            if metrics["meal"] == "snacks":
                check(card["spice_level"] >= 3, "snack spice")
    check(not client.get("/api/cart").json()["cart"]["items"], "unexpected meal edit")
    print("PASS four meal prompts")


def run(client, groq):
    login = member(client)
    check(not client.get(MEMORY).json()["inferred"], "unexpected history")
    check(turn(client, "Order my usual")["metrics"]["outcome"] == "clarification", "new member")
    check(client.patch(MEMORY, json={"cuisine": "Healthy"}).json()["cuisine"] == "Healthy", "save")
    check(client.patch(MEMORY, json={"cuisine": None}).json()["cuisine"] is None, "remove")
    order(client, "D0001")
    check(client.get(MEMORY).json()["inferred"][0]["count"] == 1, "first order")
    client.patch("/api/me", json=dict(city="Pune", address="Simulation only",
                                     lat=18.5204, lng=73.8567)).raise_for_status()
    moved = turn(client, "Order my usual")
    check(not client.get("/api/cart").json()["cart"]["items"]
          and all(d["city"] == "Pune" for d in moved["state"]["options"]), "out of city")
    client.patch("/api/me", json=dict(city="Bengaluru", address="Simulation only",
                                     lat=12.9716, lng=77.5946)).raise_for_status()
    cancelled = order(client, "D0005")
    client.post(f"{ORDERS}/{cancelled}/cancel").raise_for_status()
    check(len(client.get(MEMORY).json()["inferred"]) == 1, "cancelled dish")
    order(client, "D0005")
    check(turn(client, "Order my usual")["metrics"]["outcome"] == "clarification", "ambiguous repeat")
    order(client, "D0001")
    turn(client, "Yaad rakho mujhe teekha khana pasand hai")
    client.headers.pop("Authorization")
    token = client.post("/api/auth/login", json=login).json()["access_token"]
    client.headers["Authorization"] = "Bearer " + token
    saved = client.get(MEMORY).json()
    check(saved["spice"] == "spicy" and saved["inferred"][0]["count"] == 2, "login or ranking")
    check(turn(client, "Mera usual order dikhao")["state"]["options"][0]["id"] == "D0001", "usual")
    client.patch("/api/me", json={"budget": 150}).raise_for_status()
    turn(client, "Order my usual.")
    check(not client.get("/api/cart").json()["cart"]["items"], "over budget")
    client.patch("/api/me", json={"budget": 3000}).raise_for_status()
    client.delete(MEMORY).raise_for_status()
    check(not client.get(MEMORY).json()["inferred"], "reset")
    for dish, restriction in [("D0003", {"allergens": ["gluten"]}), ("D0002", {"diet": "veg"})]:
        order(client, dish)
        client.patch("/api/me", json=restriction).raise_for_status()
        turn(client, "Order my usual")
        check(not client.get("/api/cart").json()["cart"]["items"], "restriction")
        client.patch("/api/me", json={"allergens": [], "diet": "nonveg"}).raise_for_status()
        client.delete(MEMORY).raise_for_status()
    client.patch(MEMORY, json={"enabled": False}).raise_for_status()
    order(client, "D0001")
    check(not client.patch(MEMORY, json={"enabled": True}).json()["inferred"], "paused learning")
    order(client, "D1354", 21)
    initial = len(client.get(ORDERS).json()["orders"])
    quote = turn(client, "Order my usual.")
    check(quote["state"]["prompt"]["total"] == 2100, "wrong total")
    cid = quote["conversation_id"]
    challenge = turn(client, "Haan, confirm karo", cid, quote["state"]["prompt"]["prompt_id"])
    check(len(client.get(ORDERS).json()["orders"]) == initial, "premature placement")
    check(challenge["metrics"]["outcome"] == "awaiting_additional_approval", "second gate")
    turn(client, "हाँ", cid, challenge["state"]["prompt"]["prompt_id"])
    check(len(client.get(ORDERS).json()["orders"]) == initial + 1, "placement")
    check(turn(client, "Mera order kahan hai?", cid)["metrics"]["outcome"] == "tracked", "tracking")
    check(turn(client, "Order cancel karo.", cid)["metrics"]["outcome"] == "cancelled", "cancel")
    member(client)
    check(not client.get(MEMORY).json()["inferred"], "isolation")
    print("PASS memory, mixed-language approvals and order lifecycle")
    meals(client)
    if groq:
        availability = client.get("/api/genie/status").json()
        check(availability["state"] == "available", "provider pilot paused")
        result = turn(client, "Mujhe Mysore Masala Dosa dikhao")
        check(result["metrics"]["llm_requests"] and result["metrics"]["successful_tools"]
              and any(x["name"] == "Mysore Masala Dosa" for x in result["state"]["options"]), "provider pilot")
        print("PASS Groq read-only Hinglish pilot")
    office = client.post("/api/eval/token", json=dict(city="Pune", diet="veg", budget=400, allergens=[]))
    client.headers["Authorization"] = "Bearer " + office.json()["token"]
    result = client.post("/api/cart/items", json={"dish_id": "D0101", "quantity": 10})
    check(result.json().get("error", {}).get("code") == "BUDGET_EXCEEDED", "office budget")
    check(not client.get("/api/cart").json()["cart"]["items"], "budget changed cart")
    print("PASS separate Pune budget check, 10 x INR 143 exceeds INR 400")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--simulate", action="store_true", required=True)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--groq", action="store_true")
    args = parser.parse_args()
    with httpx.Client(base_url=f"http://127.0.0.1:{args.port}", timeout=100, trust_env=False) as http:
        run(http, args.groq)
