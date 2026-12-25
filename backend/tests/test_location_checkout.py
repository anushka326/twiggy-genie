"""Authenticated, synthetic delivery pins against the real local MCP and commerce paths."""
import json

import pytest

from tests.test_agent import outcome, tool
from tests.test_memory import MemberChat, member

pytestmark = pytest.mark.postgres
CENTRAL = dict(city="Pune", address="Central test", lat=18.5308, lng=73.8475)
WEST = dict(city="Pune", address="West test", lat=18.5074, lng=73.8077)
LIMITS = dict(diet="veg", allergens=["peanut"], budget=500)


def change(user, pin):
    return user.api("PATCH", "/api/me", pin)


def test_nearby_reloads_owned_pin_without_sending_it_to_model(member):
    first = change(member, {**CENTRAL, **LIMITS})
    before = member.turn("Find the nearest restaurants")
    assert not before["metrics"]["llm_requests"]
    assert before["state"]["options"][0]["restaurant_id"] == "R035"
    assert before["state"]["options"][0]["distance_km"] == 0.079
    other = MemberChat(member.http, member.llm, member.config)
    change(other, {**CENTRAL, **LIMITS})
    second = change(member, WEST)
    assert second["version"] == first["version"] + 1
    assert all(second[field] == value for field, value in LIMITS.items())
    # A reference to the previous card cannot mutate a line at the new pin.
    assert outcome(member.turn("Add the first one")) == "clarification"
    assert not member.api(url="/api/cart")["cart"]["items"]
    after = member.turn("Show nearby restaurants.")
    options = after["state"]["options"]
    assert options[0]["restaurant_id"] == "R083" and options[0]["distance_km"] == 1.638
    assert options[0]["eta_minutes"] == 20
    assert all(x["profile_version"] == second["version"] for x in options)
    assert other.turn("Food near me")["state"]["options"][0]["restaurant_id"] == "R035"
    member.turn("Find Chinese dishes", [tool("search_restaurants", cuisine="Chinese")], ["SHOW"])
    sent = json.dumps(member.llm.inputs)
    for pin in (CENTRAL, WEST):
        for field in ("lat", "lng", "address"):
            assert str(pin[field]) not in sent and str(pin[field]) not in json.dumps(after["events"])


def test_location_change_blocks_old_proof_and_reprices_travel(member):
    change(member, {**CENTRAL, **LIMITS})
    item = dict(dish_id="D0851", limits={"max_eta_minutes": 25})
    added = member.api("POST", "/api/cart/items", item)["cart"]
    assert added["eta_minutes"] == 21
    quote = member.api("POST", "/api/orders/preview", {})
    change(member, WEST)
    cart = member.api(url="/api/cart")["cart"]
    assert cart["eta_minutes"] > 25 and cart["blocked_by"] == "ETA_EXCEEDED"
    assert cart["total"] == added["total"] == 272
    response = member.http.post("/api/orders", headers=member.headers,
                                json={"confirmation_id": quote["confirmation_id"], "approval": "yes"})
    assert response.json()["error"]["code"] == "INVALID_CONFIRMATION"
    assert not member.api(url="/api/orders")["orders"]


def test_order_has_no_payment_authority(member):
    change(member, {**CENTRAL, **LIMITS})
    member.api("POST", "/api/cart/items", dict(dish_id="D0851"))
    for attempt in ({"approval": "yes"}, {"payment_success": True, "approval": "yes"}):
        response = member.http.post("/api/orders", headers=member.headers, json=attempt)
        assert response.status_code == 422
    assert member.api(url="/api/orders")["orders"] == []
    quote = member.api("POST", "/api/orders/preview", {})
    body = dict(confirmation_id=quote["confirmation_id"], approval="yes")
    receipt = member.api("POST", "/api/orders", body)
    assert receipt["state"] == "placed" and receipt["order"]["total"] == 272
    assert "payment" not in json.dumps(receipt).lower()
    assert member.http.post("/api/orders", headers=member.headers, json=body).status_code == 409
    assert len(member.api(url="/api/orders")["orders"]) == 1


def test_outside_pin_is_only_a_simulation_and_unknown_city_rejected(member):
    change(member, {**CENTRAL, **LIMITS, "lat": 0.0, "lng": 0.0})
    closest = member.api(url="/api/restaurants?sort=distance")["restaurants"][0]
    assert closest["restaurant"]["city"] == "Pune"
    assert closest["example_dish"]["distance_km"] > 8000
    result = member.http.patch("/api/me", headers=member.headers, json={**WEST, "city": "Goa"})
    assert result.status_code == 422
    assert member.api(url="/api/me")["city"] == "Pune"
