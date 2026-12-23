"""Real MCP over Uvicorn loopback. The only database is the rolled-back test schema."""
import asyncio
import socket
import threading
import time
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import httpx
import jwt
import pytest
import sqlalchemy as sa
import uvicorn
from jsonschema import Draft202012Validator
from mcp import MCPError

from app.application import create_app
from app.mcp.client import connect
from app.models.commerce import Confirmation, Order
from app.models.foundation import Dish, Profile, Restaurant
from scripts.verify_mcp import call, discover, invoke
from tests.test_api import signup
from tests.test_commerce import token

pytestmark = pytest.mark.postgres


@contextmanager
def listening(app):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config(
            app, access_log=False, log_level="warning", lifespan="on",
        ))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            for _ in range(200):
                if server.started or not thread.is_alive():
                    break
                time.sleep(0.05)
            assert server.started
            yield f"http://127.0.0.1:{sock.getsockname()[1]}"
        finally:
            server.should_exit = True
            thread.join(timeout=10)
            assert not thread.is_alive()


@pytest.fixture
def url(api):
    with listening(api.app) as base:
        yield base


def test_protocol_and_declarations(api, url):
    bearer = token(api)

    async def exercise():
        async with connect(url, bearer, legacy=True) as sdk:
            assert sdk.protocol_version == "2025-11-25"
            tools = await discover(sdk)
            assert {name for name, t in tools.items() if t.annotations.read_only_hint} == {
                "search_restaurants", "get_menu", "view_cart",
            }
            assert tools["cancel_order"].annotations.idempotent_hint
            assert tools["add_to_cart"].annotations.destructive_hint
            for tool in tools.values():
                assert not tool.annotations.open_world_hint
                for prop in tool.input_schema["properties"].values():
                    assert prop["description"]
            with pytest.raises(MCPError) as caught:
                await sdk.call_tool("missing_tool", {})
            assert caught.value.code == -32602
            bad = await call(sdk, "view_cart", {"user_id": "someone"}, error="INVALID_INPUT")
            assert Draft202012Validator(tools["view_cart"].output_schema).is_valid(bad)
            assert "someone" not in str(bad)
        async with connect(url, bearer) as sdk:
            assert sdk.protocol_version == "2026-07-28"
            await discover(sdk)
            assert (await call(sdk, "view_cart"))["cart"]["items"] == []

    asyncio.run(exercise())


def test_http_security_and_negotiation(api, settings, url):
    bearer = token(api)
    key = settings.jwt_secret.get_secret_value()
    claims = jwt.decode(bearer, key, algorithms=["HS256"], audience=settings.jwt_mcp_audience)
    with httpx.Client(base_url=url, timeout=60, trust_env=False, follow_redirects=False) as http:
        for method in ["POST", "GET", "DELETE"]:
            response = http.request(method, "/mcp")
            assert response.status_code == 401 and response.headers["WWW-Authenticate"] == "Bearer"
        for changes in [dict(exp=datetime.now(UTC) - timedelta(seconds=1)), dict(iss="wrong"),
                        dict(aud="wrong"), dict(sub=str(uuid4()))]:
            bad = jwt.encode({**claims, **changes}, key, "HS256")
            assert http.post("/mcp", headers={"Authorization": "Bearer " + bad}).status_code == 401
        for bad in ["Basic abc", "Bearer invalid", "Bearer " + bearer + "x"]:
            assert http.post("/mcp", headers={"Authorization": bad}).status_code == 401
        auth = ("Authorization", "Bearer " + bearer)
        assert http.post("/mcp", headers=[auth, auth]).status_code == 401
        http.headers.update(dict([auth]))
        for path in ["/mcp/mcp", "/api/mcp", "/mcp/sse"]:
            assert http.post(path).status_code == 404
        assert http.get("/mcp").status_code == 405
        assert http.delete("/mcp").status_code == 405
        assert http.post("/mcp", headers={"Host": "unknown.invalid"}, json={}).status_code == 421
        assert http.post("/mcp", headers={"Origin": "https://unknown.invalid"}, json={}).status_code == 403
        assert http.post("/mcp", headers={"Accept": "text/plain"}, json={}).status_code == 406
        assert http.post("/mcp", json={"data": "a" * 65536}).status_code == 413
        # Raw probes below test the SDK's HTTP framing and JSON-RPC handling.
        headers = {"Accept": "application/json, text/event-stream",
                   "MCP-Protocol-Version": "2025-11-25"}
        message = {"jsonrpc": "2.0", "id": 9, "method": "tools/list"}
        reply = http.post("/mcp", json=message, headers=headers)
        assert reply.status_code == 200 and "mcp-session-id" not in reply.headers
        assert reply.json()["id"] == 9 and len(reply.json()["result"]["tools"]) == 8
        notification = {"jsonrpc": "2.0", "method": "notifications/initialized"}
        assert http.post("/mcp", json=notification, headers=headers).status_code == 202
        unknown = http.post("/mcp", json={**message, "method": "wrong/method"}, headers=headers)
        assert unknown.json()["error"]["code"] == -32601


def test_filtered_catalogue_and_guardrails(api, url):
    veg, jain = token(api), token(api, diet="jain")

    async def exercise():
        async with connect(url, veg) as one, connect(url, jain) as two:
            found = await call(one, "search_restaurants", {
                "query": "dosa", "city": "Bengaluru", "restaurant_name": "Chaat",
                "cuisine": "South Indian", "min_rating": 4.7, "sort": "eta", "limit": 1,
                "min_spice": 4, "max_spice": 4, "min_price": 343, "max_price": 343,
                "limits": {"max_eta_minutes": 37}, "max_total": 343,
            })
            item = found["restaurants"][0]
            assert item["example_dish"]["id"] == "D0001" and item["eta_minutes"] == 37
            assert not (await call(one, "search_restaurants", {
                "dish_id": "D0001", "max_total": 350, "limits": {"max_total": 342},
            }))["restaurants"]
            menu = await call(one, "get_menu", {"restaurant_id": "R001", "diet": "nonveg"})
            assert {"D0003", "D0004"} <= {d["id"] for d in menu["dishes"] if d["name"] == "Rava Upma"}
            assert all(d["veg_type"] == "veg" and "peanut" not in d["allergens"] for d in menu["dishes"])
            assert "description" not in str(await call(one, "get_menu", {"restaurant_id": "R007"}))
            await call(one, "get_menu", {"restaurant_id": "R999"}, error="NOT_FOUND")
            await call(two, "add_to_cart", {"dish_id": "D0001"}, error="DIET_CONFLICT")
            for key, code in [("D0002", "DIET_CONFLICT"), ("D0010", "ALLERGEN_CONFLICT"),
                              ("D0305", "RESTAURANT_CLOSED")]:
                await call(one, "add_to_cart", {"dish_id": key, "limits": {"diet": "nonveg"}},
                           error=code)
            await call(one, "add_to_cart", {"dish_id": "D0001", "quantity": 3}, error="BUDGET_EXCEEDED")
            for bad in [{"quantity": 0}, {"quantity": True}, {"unit_price": 1}, {"action": "clear"}]:
                await call(one, "add_to_cart", {"dish_id": "D0001", **bad}, error="INVALID_INPUT")
            assert not (await call(one, "view_cart"))["cart"]["items"]

    asyncio.run(exercise())


def test_edit_actions_and_preview_invalidation(api, url):
    bearer = token(api)

    async def exercise():
        async with connect(url, bearer) as sdk:
            async def edit(**data):
                return (await call(sdk, "add_to_cart", data))["cart"]

            change = dict(dish_id="D0001", quantity=2, request_id=str(uuid4()))
            assert (await edit(**change))["total"] == 686
            assert (await edit(**change))["total"] == 686
            preview = await call(sdk, "preview_order")
            assert (await edit(action="set", dish_id="D0001", quantity=1))["total"] == 343
            await call(sdk, "place_order", approve(preview), error="INVALID_CONFIRMATION")
            await call(sdk, "add_to_cart", {"dish_id": "D0151"}, error="MIXED_RESTAURANTS")
            swapped = await edit(action="replace", dish_id="D0005", replace_dish_id="D0001")
            assert swapped["total"] == 286
            assert not (await edit(action="remove", dish_id="D0005"))["items"]
            await edit(dish_id="D0001")
            assert not (await edit(action="clear"))["items"]

    asyncio.run(exercise())


def approve(preview):
    return {"confirmation_id": preview["confirmation_id"], "approval": "yes"}


def count_orders(db):
    return db.scalar(sa.select(sa.func.count()).select_from(Order))


def test_member_evaluator_isolation_and_duplicate_placement(api, db, url):
    member = signup(api)[1]["access_token"]
    evaluator = token(api)

    async def exercise():
        async with (connect(url, member) as owner, connect(url, evaluator) as stranger,
                    connect(url, member, legacy=True) as retry):
            await call(owner, "add_to_cart", {"dish_id": "D0001"})
            mine, theirs = await asyncio.gather(call(owner, "view_cart"), call(stranger, "view_cart"))
            assert mine["cart"]["total"] == 343 and not mine["cart"]["approximate_location"]
            assert theirs["cart"]["items"] == [] and theirs["cart"]["approximate_location"]
            preview = await call(owner, "preview_order")
            assert count_orders(db) == 0
            proof = approve(preview)
            for invalid in [{"approval": "yes"}, {"confirmation_id": proof["confirmation_id"]},
                            {**proof, "approval": "no"}]:
                await call(owner, "place_order", invalid, error="INVALID_INPUT")
            await call(owner, "place_order", {**proof, "confirmation_id": "fake"},
                       error="INVALID_CONFIRMATION")
            await call(stranger, "place_order", proof, error="INVALID_CONFIRMATION")
            results = await asyncio.gather(invoke(owner, "place_order", proof),
                                           invoke(retry, "place_order", proof))
            assert count_orders(db) == 1 and sum(r["ok"] for r in results) == 1
            assert next(r for r in results if not r["ok"])["error"]["code"] == "INVALID_CONFIRMATION"
            order = {"order_id": next(r for r in results if r["ok"])["order_id"]}
            await call(owner, "place_order", proof, error="INVALID_CONFIRMATION")
            await call(stranger, "track_order", order, error="NOT_FOUND")
            await call(stranger, "cancel_order", order, error="NOT_FOUND")
            status = (await call(owner, "track_order", order))["order"]
            assert status["can_cancel"] and status["events"][0]["status"] == "PLACED"
            cancelled = await call(owner, "cancel_order", order)
            assert cancelled["order"]["status"] == "CANCELLED"
            assert (await call(owner, "track_order", order)) == cancelled

    asyncio.run(exercise())


def test_expired_or_changed_snapshot(api, db, url):
    bearer = token(api)

    async def exercise():
        async with connect(url, bearer) as sdk:
            await call(sdk, "add_to_cart", {"dish_id": "D0001"})
            for change, reason in [
                (sa.update(Confirmation).values(expires_at=datetime.now(UTC) - timedelta(minutes=1)),
                 "PREVIEW_EXPIRED"),
                (sa.update(Profile).values(version=Profile.version + 1), "PREVIEW_CHANGED"),
                (sa.update(Dish).where(Dish.id == "D0001").values(price=344), "PREVIEW_CHANGED"),
                (sa.update(Restaurant).where(Restaurant.id == "R001").values(is_open=False),
                 "RESTAURANT_CLOSED"),
            ]:
                preview = await call(sdk, "preview_order")
                db.execute(change)
                await call(sdk, "place_order", approve(preview), error=reason)
                assert count_orders(db) == 0

    asyncio.run(exercise())


def test_confirmation_threshold_restart_and_late_cancellation(api, db, settings):
    bearer = token(api, budget=3000)

    async def place(url):
        async with connect(url, bearer) as sdk:
            await call(sdk, "add_to_cart", {"dish_id": "D1354", "quantity": 20})
            exact = await call(sdk, "preview_order")
            assert exact["cart"]["total"] == 2000 and not exact["requires_additional_confirmation"]
            assert (await call(sdk, "place_order", approve(exact)))["state"] == "placed"
            await call(sdk, "add_to_cart", {"dish_id": "D1354", "quantity": 21})
            high = await call(sdk, "preview_order")
            assert high["requires_additional_confirmation"]
            proof = approve(high)
            challenge = await call(sdk, "place_order", proof)
            assert challenge["state"] == "additional_confirmation_required" and challenge["total"] == 2100
            assert challenge["expires_at"] == high["expires_at"] and count_orders(db) == 1
            await call(sdk, "place_order", proof, error="INVALID_CONFIRMATION")
            await call(sdk, "place_order", {**proof, "additional_confirmation_id": "fake"},
                       error="INVALID_CONFIRMATION")
            proof["additional_confirmation_id"] = challenge["additional_confirmation_id"]
            placed = await call(sdk, "place_order", proof)
            assert count_orders(db) == 2
            await call(sdk, "place_order", proof, error="INVALID_CONFIRMATION")
            return {"order_id": placed["order_id"]}

    async def track(url, order):
        async with connect(url, bearer) as sdk:
            tracked = (await call(sdk, "track_order", order))["order"]
            assert [e["status"] for e in tracked["events"]] == [
                "PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED",
            ]
            await call(sdk, "cancel_order", order, error="CANNOT_CANCEL")

    with listening(api.app) as base:
        order = asyncio.run(place(base))
    db.execute(sa.update(Order).values(placed_at=datetime.now(UTC) - timedelta(days=1)))
    with listening(create_app(settings, db)) as restarted:
        asyncio.run(track(restarted, order))
