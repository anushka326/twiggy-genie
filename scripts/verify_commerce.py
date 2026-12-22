"""Live local test. Creates two evaluator users and two simulated development orders."""
import argparse
import time
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import httpx

BASE = "http://127.0.0.1:8000"


def request(method, path, token=None, data=None, expected=200):
    headers = {"Authorization": "Bearer " + token} if token else {}
    with httpx.Client(base_url=BASE, trust_env=False, timeout=60) as client:
        response = client.request(method, path, headers=headers, json=data)
    if response.status_code == 200 and path == "/docs":
        assert "SwaggerUIBundle" in response.text
        print("GET /docs 200 Swagger UI")
        return
    body = response.json()
    status = response.status_code
    code = body.get("error", {}).get("code")
    print(method, path.split("?")[0], status, code or "", flush=True)
    if isinstance(expected, str):
        assert code == expected and status >= 400
    else:
        assert status == expected
    return body


def verify():
    request("GET", "/docs")
    assert "/api/orders" in request("GET", "/openapi.json")["paths"]
    request("GET", "/health")
    request("GET", "/ready")
    profile = {"diet": "veg", "city": "Bengaluru", "budget": 800, "allergens": ["peanut"]}
    first, second = [request("POST", "/api/eval/token", data=profile)["token"] for _ in range(2)]
    choices = request("GET", "/api/restaurants?cuisine=South%20Indian&query=dosa", first)
    match = next(x for x in choices["restaurants"] if x["restaurant"]["id"] == "R001")
    print("Search", choices["total_matches"], match["restaurant"]["name"], match["matching_dishes"])
    menu = request("GET", "/api/restaurants/R001/menu", first)
    dish = next(x for x in menu["dishes"] if x["id"] == "D0001")
    print("Menu", {k: dish[k] for k in ("id", "name", "price", "distance_km", "travel_minutes",
                                       "prep_minutes", "eta_minutes")})
    for item, code in (("D0010", "ALLERGEN_CONFLICT"), ("D0002", "DIET_CONFLICT"),
                       ("D0305", "RESTAURANT_CLOSED")):
        request("POST", "/api/cart/items", first, {"dish_id": item}, code)
    add = {"dish_id": dish["id"]}
    request("POST", "/api/cart/items", first, add)
    request("POST", "/api/cart/items", first, dict(add, action="set", quantity=2))
    rejected = request("POST", "/api/cart/items", first, add, "BUDGET_EXCEEDED")
    print("Budget rejection", rejected["error"]["details"])
    cart = request("GET", "/api/cart", first)["cart"]
    print("Cart INR", cart["total"])
    assert cart["total"] == 2 * dish["price"]
    assert not request("GET", "/api/cart", second)["cart"]["items"]
    request("POST", "/api/cart/items", second, dict(add, user_id="foreign"), "INVALID_INPUT")
    preview = request("POST", "/api/orders/preview", first, {})
    approval = {"confirmation_id": preview["confirmation_id"], "approval": "yes"}
    request("POST", "/api/orders", first, {}, "INVALID_INPUT")
    request("POST", "/api/orders", first, {"confirmation_id": approval["confirmation_id"]}, "INVALID_INPUT")
    request("POST", "/api/orders", second, approval, "INVALID_CONFIRMATION")

    # Separate HTTP connections and server sessions race on the same user and preview.
    barrier = Barrier(2)

    def race():
        with httpx.Client(base_url=BASE, trust_env=False, timeout=60) as client:
            barrier.wait(timeout=15)
            return client.post("/api/orders", headers={"Authorization": "Bearer " + first},
                               json=approval)

    with ThreadPoolExecutor(max_workers=2) as workers:
        results = list(workers.map(lambda _: race(), range(2)))
    assert sorted(r.status_code for r in results) == [200, 409]
    assert next(r.json() for r in results if r.status_code == 409)["error"]["code"] == "INVALID_CONFIRMATION"
    placed = next(r.json() for r in results if r.status_code == 200)
    assert placed["order"]["status"] == "PLACED" and placed["order"]["total"] == cart["total"]
    print("Race: one PLACED, one INVALID_CONFIRMATION")
    path = "/api/orders/" + placed["order_id"]
    request("POST", "/api/orders", first, approval, "INVALID_CONFIRMATION")
    assert len(request("GET", "/api/orders", first)["orders"]) == 1
    request("GET", path, second, expected="NOT_FOUND")
    request("POST", path + "/cancel", second, expected="NOT_FOUND")
    assert not request("GET", "/api/cart", first)["cart"]["items"]

    request("POST", "/api/cart/items", first, add)
    second_preview = request("POST", "/api/orders/preview", first, {})
    order = request("POST", "/api/orders", first,
                    {"confirmation_id": second_preview["confirmation_id"], "approval": "yes"})
    cancelled = request("POST", "/api/orders/" + order["order_id"] + "/cancel", first)
    assert cancelled["order"]["status"] == "CANCELLED"
    print("Separate order CANCELLED")
    deadline = time.monotonic() + 75
    while True:
        events = request("GET", path, first)["order"]["events"]
        print("History", [e["status"] for e in events])
        if len(events) >= 2:
            assert [e["status"] for e in events[:2]] == ["PLACED", "ACCEPTED"]
            break
        assert time.monotonic() < deadline
        time.sleep(6)
    print("Live commerce checks passed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--development", required=True, action="store_true",
                        help="Confirm the local server uses a development database.")
    parser.parse_args()
    verify()
