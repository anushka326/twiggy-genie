"""PostgreSQL tests. All catalogue changes occur only inside the temporary test schema."""
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.models.commerce import CartItem, Confirmation, Order, OrderItem
from app.models.foundation import Dish, Profile, Restaurant, User
from app.schemas.commerce import Edit, Limits, Placement, PreviewInput
from app.services import cart, checkout, orders

pytestmark = pytest.mark.postgres


@pytest.fixture
def session(db):
    with Session(db, expire_on_commit=False, join_transaction_mode="create_savepoint") as s:
        yield s


@pytest.fixture
def owner(session):
    user = User(kind="eval", expires_at=datetime.now(UTC) + timedelta(hours=1))
    session.add(user)
    session.flush()
    session.add(Profile(user_id=user.id, diet="veg", city="Bengaluru", lat=13.04221,
                        lng=77.61355, approximate_location=True, allergens=["peanut"], budget=3000))
    session.commit()
    return user


def token(api, **changes):
    payload = dict(diet="veg", city="Bengaluru", allergens=["peanut"], budget=800)
    response = api.request("POST", "/api/eval/token", json={**payload, **changes})
    assert response.status_code == 200
    return response.json()["token"]


def test_search_menu_and_compound_filters(api):
    bearer = token(api)

    def get(path, status=200, **params):
        response = api.request("GET", "/api/restaurants" + path, token=bearer, params=params)
        assert response.status_code == status
        return response.json()

    found = get("", city="Bengaluru", cuisine="South Indian", restaurant_name="Chaat",
                query="Dosa", min_rating=4.7, min_price=343, max_price=343,
                min_spice=4, max_spice=4, max_eta_minutes=37, limit=1)
    assert found["total_matches"] == 1
    match = found["restaurants"][0]
    assert match["restaurant"]["id"] == "R001" and match["restaurant"]["is_open"]
    assert match["example_dish"]["id"] == "D0001"
    assert match["eta_minutes"] == 37 and match["min_price"] == 343
    assert not get("", dish_id="D0001", max_eta_minutes=36)["restaurants"]
    assert not get("", query="no_such_dish_xyz")["restaurants"]
    assert not get("", cuisine="Chinese", exclude_allergens=["soy"])["restaurants"]
    assert get("", 409, city="Delhi")["error"]["code"] == "CITY_MISMATCH"
    assert all(not m["restaurant"]["is_open"] for m in get("", is_open=False)["restaurants"])
    ranked = get("", sort="price", limit=3)
    prices = [m["min_price"] for m in ranked["restaurants"]]
    assert len(prices) == 3 and prices == sorted(prices)
    menu = get("/R001/menu")["dishes"]
    assert "D0013" in {d["id"] for d in menu if d["spice_level"] == 0}
    assert {"D0003", "D0004"} <= {d["id"] for d in menu if d["name"] == "Rava Upma"}
    assert all(d["veg_type"] == "veg" and "peanut" not in d["allergens"] for d in menu)
    jain = get("/R001/menu", diet="jain", exclude_allergens=["gluten"])["dishes"]
    assert jain and all(d["jain_friendly"] and "gluten" not in d["allergens"] for d in jain)
    assert "description" not in get("/R007/menu")["restaurant"]
    get("/R999/menu", 404)
    get("/bad/menu", 422)
    get("/R001/menu", 404, dish_id="D9999")
    get("/R001/menu", 404, dish_id="D0151")


def test_http_isolation_cart_and_consent(api):
    a, b = token(api), token(api)
    assert api.request("GET", "/api/cart").status_code == 401

    def call(method, path, data=None, owner=a, expected=200):
        result = api.request(method, "/api/" + path, token=owner, json=data)
        assert result.status_code == expected
        return result.json()

    call("POST", "orders/preview", {}, expected=409)
    for key, status, code in [
        ("wrong", 422, "INVALID_INPUT"), ("D9999", 404, "NOT_FOUND"),
        ("D0010", 409, "ALLERGEN_CONFLICT"), ("D0305", 409, "RESTAURANT_CLOSED"),
        ("D0002", 409, "DIET_CONFLICT"), ("D0159", 409, "DIET_CONFLICT"),
    ]:
        failure = call("POST", "cart/items", {"dish_id": key}, expected=status)
        assert failure["error"]["code"] == code
    add = dict(dish_id="D0001", request_id=str(uuid4()))
    assert call("POST", "cart/items", add)["cart"]["total"] == 343
    assert call("POST", "cart/items", add)["cart"]["total"] == 343
    call("POST", "cart/items", dict(add, quantity=2), expected=409)
    call("POST", "cart/items", dict(add, user_id=str(uuid4())), expected=422)
    assert call("GET", "cart", owner=b)["cart"]["items"] == []
    call("DELETE", "cart/items/D0001", owner=b, expected=404)
    preview = call("POST", "orders/preview", {})
    assert call("GET", "orders")["orders"] == []
    place = {"confirmation_id": preview["confirmation_id"], "approval": "yes"}
    call("POST", "orders", {}, expected=422)
    call("POST", "orders", {"confirmation_id": preview["confirmation_id"]}, expected=422)
    call("POST", "orders", dict(place, confirmation_id="invalid"), expected=409)
    call("POST", "orders", place, owner=b, expected=409)
    order = call("POST", "orders", place)
    assert order["order"]["total"] == 343 and order["order"]["status"] == "PLACED"
    call("POST", "orders", place, expected=409)
    assert call("GET", "cart")["cart"]["total"] == 0
    assert len(call("GET", "orders")["orders"]) == 1
    path = "orders/" + order["order_id"]
    call("GET", path, owner=b, expected=404)
    call("POST", path + "/cancel", owner=b, expected=404)
    assert not call("GET", "orders", owner=b)["orders"]


def test_edits_are_atomic_and_limits_stick(session, owner, settings):
    def edit(key, **kw):
        return cart.add_to_cart(session, owner, Edit(dish_id=key, **kw), 20).cart

    assert edit("D0001", quantity=2, limits=Limits(max_total=686)).total == 686
    with pytest.raises(ApiError) as failure:
        edit("D0001", limits=Limits(max_total=9999))
    assert failure.value.details == {"total": 1029, "budget": 686, "difference": 343}
    assert edit("D0001", action="set", quantity=1).total == 343
    before = checkout.preview_order(session, owner, PreviewInput(), settings)
    with pytest.raises(ApiError) as failure:
        edit("D0151")
    assert failure.value.code == "MIXED_RESTAURANTS"
    with pytest.raises(ApiError):
        edit("D0010", action="replace", replace_dish_id="D0001")
    swapped = edit("D0005", action="replace", replace_dish_id="D0001")
    assert swapped.items[0].quantity == 1 and swapped.total == 286
    with pytest.raises(ApiError):
        checkout.place_order(session, owner, approve(before), settings)
    both = edit("D0013")
    assert both.total == both.subtotal == 572
    assert both.estimate.prep_minutes == both.eta_minutes == 30
    assert edit("D0013", action="remove").total == 286
    assert cart.clear_cart(session, owner, 20).cart.items == []
    assert edit("D0151").restaurant_id == "R007"


def approve(preview, challenge=None):
    return Placement(confirmation_id=preview.confirmation_id, approval="yes",
                     additional_confirmation_id=challenge)


def make_preview(session, owner, config, quantity=1, key="D0001"):
    cart.add_to_cart(session, owner, Edit(dish_id=key, quantity=quantity), 20)
    return checkout.preview_order(session, owner, PreviewInput(), config)


def test_exact_threshold_and_immutable_receipt(session, owner, settings):
    preview = make_preview(session, owner, settings, 20, "D1354")
    assert preview.cart.total == 2000 and not preview.requires_additional_confirmation
    placed = checkout.place_order(session, owner, approve(preview), settings)
    assert placed.state == "placed"
    session.execute(update(Dish).where(Dish.id == "D1354").values(price=101, name="Changed"))
    session.commit()
    view = orders.track_order(session, owner, placed.order_id, settings).order
    assert view.items[0].unit_price == 100 and view.items[0].name == "Fruit Custard"
    assert view.total == 2000 and session.scalar(select(func.count()).select_from(OrderItem)) == 1


def test_second_confirmation_and_replays(session, owner, settings):
    preview = make_preview(session, owner, settings, 21, "D1354")
    assert preview.cart.total == 2100 and preview.requires_additional_confirmation
    with pytest.raises(ApiError):
        checkout.place_order(session, owner, approve(preview, "forged"), settings)
    challenge = checkout.place_order(session, owner, approve(preview), settings)
    assert challenge.state == "additional_confirmation_required"
    assert challenge.expires_at == preview.expires_at
    assert session.scalar(select(func.count()).select_from(Order)) == 0
    for wrong in (None, "wrong"):
        with pytest.raises(ApiError):
            checkout.place_order(session, owner, approve(preview, wrong), settings)
    both = approve(preview, challenge.additional_confirmation_id)
    assert checkout.place_order(session, owner, both, settings).state == "placed"
    with pytest.raises(ApiError):
        checkout.place_order(session, owner, both, settings)
    assert session.scalar(select(func.count()).select_from(Order)) == 1


def test_expiry_supersession_and_edited_challenge(session, owner, settings):
    first = make_preview(session, owner, settings, 21, "D1354")
    preview = checkout.preview_order(session, owner, PreviewInput(), settings)
    with pytest.raises(ApiError):
        checkout.place_order(session, owner, approve(first), settings)
    with pytest.raises(ApiError) as exc:
        checkout.place_order(session, owner, approve(preview), settings, lambda: preview.expires_at)
    assert exc.value.code == "PREVIEW_EXPIRED"
    challenge = checkout.place_order(session, owner, approve(preview), settings)
    both = approve(preview, challenge.additional_confirmation_id)
    with pytest.raises(ApiError) as exc:
        checkout.place_order(session, owner, both, settings, lambda: challenge.expires_at)
    assert exc.value.code == "PREVIEW_EXPIRED"
    cart.clear_cart(session, owner, 20)
    with pytest.raises(ApiError):
        checkout.place_order(session, owner, both, settings)
    assert session.scalar(select(func.count()).select_from(Order)) == 0


def test_revalidate_after_changes(session, owner, settings):
    preview = make_preview(session, owner, settings)
    # Simulate concurrent changes exclusively in this rollback-only schema.
    for model, values, code in [
        (Restaurant, {"is_open": False}, "RESTAURANT_CLOSED"),
        (Dish, {"price": 345}, "PREVIEW_CHANGED"),
        (Dish, {"allergens": ["peanut"]}, "ALLERGEN_CONFLICT"),
        (Dish, {"veg_type": "nonveg"}, "DIET_CONFLICT"),
        (CartItem, {"quantity": 2}, "PREVIEW_CHANGED"),
        (Profile, {"budget": 342}, "BUDGET_EXCEEDED"),
        (Profile, {"version": 2}, "PREVIEW_CHANGED"),
    ]:
        save = session.begin_nested()
        stmt = update(model)
        if model is Restaurant:
            stmt = stmt.where(Restaurant.id == "R001")
        if model is Dish:
            stmt = stmt.where(Dish.id == "D0001")
        session.execute(stmt.values(**values))
        with pytest.raises(ApiError) as exc:
            checkout.place_order(session, owner, approve(preview), settings)
        assert exc.value.code == code
        save.rollback()
    assert session.scalar(select(func.count()).select_from(Order)) == 0
    row = session.scalar(select(Confirmation))
    assert row.token_digest != preview.confirmation_id


def test_restart_catches_up_and_delivered_cannot_cancel(session, owner, settings, db):
    preview = make_preview(session, owner, settings)
    placed = checkout.place_order(session, owner, approve(preview), settings)
    future = placed.order.placed_at + timedelta(days=1)
    with Session(db, expire_on_commit=False, join_transaction_mode="create_savepoint") as fresh:
        result = orders.track_order(fresh, owner, placed.order_id, settings, lambda: future)
        assert [e.status for e in result.order.events] == list(orders.FORWARD)
        assert len({e.occurred_at for e in result.order.events}) == 5
        with pytest.raises(ApiError) as exc:
            orders.cancel_order(fresh, owner, placed.order_id, settings, lambda: future)
        assert exc.value.code == "CANNOT_CANCEL"


def test_cancel_before_and_after_cutoff(session, owner, settings):
    for index in (0, 1):
        preview = make_preview(session, owner, settings)
        placed = checkout.place_order(session, owner, approve(preview), settings)
        stamp = placed.order.placed_at + timedelta(seconds=settings.simulator_seconds[index])
        if index == 1:
            with pytest.raises(ApiError):
                orders.cancel_order(session, owner, placed.order_id, settings, lambda: stamp)
            continue
        result = orders.cancel_order(session, owner, placed.order_id, settings, lambda: stamp)
        assert [e.status for e in result.order.events] == ["PLACED", "ACCEPTED", "CANCELLED"]
        later = stamp + timedelta(days=1)
        repeated = orders.cancel_order(session, owner, placed.order_id, settings, lambda: later)
        assert repeated.order.status == "CANCELLED" and len(repeated.order.events) == 3
