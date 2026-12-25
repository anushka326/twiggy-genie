"""Print a Markdown table from synthetic Pune pins and loopback commerce + Genie.
Requires a disposable seeded server. Never queries a device or accepts a real pin.
"""
import argparse
import math
from uuid import uuid4

import httpx

PINS = [
    ("Shivajinagar", 18.5308, 73.8475),
    ("Kothrud", 18.5074, 73.8077),
    ("Hinjawadi", 18.5913, 73.7389),
    ("Pimpri", 18.6298, 73.7997),
    ("Viman Nagar", 18.5679, 73.9143),
    ("Hadapsar", 18.5089, 73.9260),
    ("Outside catalogue", 0.0, 0.0),
]


def verify(test, detail):
    if not test:
        raise RuntimeError(detail)


def run(http):
    profile = dict(diet="veg", allergens=["peanut"], budget=500, city="Pune",
                   address="Synthetic test", lat=PINS[0][1], lng=PINS[0][2])
    signup = http.post("/api/auth/signup", json=dict(email=uuid4().hex + "@example.org",
                                                     password=uuid4().hex, profile=profile))
    signup.raise_for_status()
    http.headers["Authorization"] = "Bearer " + signup.json()["access_token"]
    chats = "/api/chat/conversations"
    conversation = http.post(chats, json={}).json()["conversation_id"]
    table = ["| Test pin | Nearest open restaurant | km | Min ETA | Eligible dishes | Genie first dish and ETA |",
             "| --- | --- | ---: | ---: | ---: | --- |"]
    details = []
    for name, lat, lng in PINS:
        saved = http.patch("/api/me", json=dict(city="Pune", lat=lat, lng=lng, address=name + " test"))
        saved.raise_for_status()
        current = saved.json()
        verify(all(current[k] == profile[k] for k in ("diet", "allergens", "budget")), "safety settings")
        result = http.get("/api/restaurants", params=dict(sort="distance", limit=20)).json()
        rows = result["restaurants"]
        keys = [(r["example_dish"]["distance_km"], r["restaurant"]["id"]) for r in rows]
        verify(keys and len(keys) == result["total_matches"] and keys == sorted(keys), "distance ranking")
        verify(all(r["restaurant"]["city"] == "Pune" and r["restaurant"]["is_open"] for r in rows), "city")
        distance, rid = keys[0]
        menu = http.get(f"/api/restaurants/{rid}/menu").json()
        dishes = menu["dishes"]
        verify(menu["distance_km"] == distance and len(dishes) == rows[0]["matching_dishes"], "menu")
        verify(all(d["veg_type"] == "veg" and "peanut" not in d["allergens"] and d["price"] <= 500
                   and d["distance_km"] == distance and d["eta_minutes"] == d["prep_minutes"] + d["travel_minutes"]
                   and abs(d["travel_minutes"] - math.ceil(distance * 3)) <= 1 for d in dishes), "dish")
        eta = min(d["eta_minutes"] for d in dishes)
        verify(eta == menu["eta_minutes"] == rows[0]["eta_minutes"], "minimum ETA")
        answer = http.post(f"{chats}/{conversation}/messages",
                           json=dict(message="Show nearby restaurants.", event_id=str(uuid4()))).json()
        metrics = answer["metrics"]
        verify(metrics["outcome"] == "recommended" and not metrics["llm_requests"]
               and metrics["successful_tools"] == 1 and metrics["tools"][0]["tool"] == "search_restaurants"
               and metrics["tools"][0]["arguments"]["sort"] == "distance", "MCP search")
        options = answer["state"]["options"]
        verify(len(options) == min(3, len(keys)), "recommendation count")
        for card, row in zip(options, rows):
            verify(card["profile_version"] == current["version"]
                   and all(card[k] == row["example_dish"][k] for k in
                           ("restaurant_id", "id", "distance_km", "eta_minutes")), "MCP agreement")
        first = options[0]
        venue = menu["restaurant"]["name"]
        table.append(f"| {name} ({lat}, {lng}) | {venue} {rid} | {distance:.3f} | {eta} min | {len(dishes)} "
                     f"| {first['id']} {first['name']} · {first['eta_minutes']} min |")
        details.extend([f"### {name}", "", "Nearest first · " + " → ".join(key for _, key in keys), "",
                        "Genie · " + ", ".join(f"{x['restaurant_id']} / {x['id']}" for x in options), "",
                        "Eligible menu · " + ", ".join(f"{d['id']} {d['name']}" for d in dishes), ""])
    verify(not http.get("/api/cart").json()["cart"]["items"], "unexpected change")
    verify(not http.get("/api/orders").json()["orders"], "unexpected placement")
    print("\n".join([*table, "", *details]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--simulate", action="store_true", required=True)
    parser.add_argument("--port", type=int, required=True)
    args = parser.parse_args()
    with httpx.Client(base_url=f"http://127.0.0.1:{args.port}", timeout=60, trust_env=False) as client:
        run(client)
