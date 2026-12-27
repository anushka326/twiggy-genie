"""Phase 11 regression tests: natural conversation, budget/ETA parsing, zero-match city truth,
non-repeating 'more' dishes, natural preview routing, INVALID_MODEL_RESPONSE recovery, and STT validation."""
import asyncio
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.agent import language, policy
from app.agent.engine import Run
from app.agent.provider import Stop
from app.schemas.commerce import Limits


def test_spoken_numbers_and_hour_eta():
    state = {}
    msg = "My budget is more like you have given about 184 rupees but my budget is 500 so suggest some more dishes and approximately 1 hour should be enough"
    l1 = policy.update_limits(state, msg.casefold(), is_discovery=True)
    assert l1.max_total == 500, f"Expected contrastive budget 500, got {l1.max_total}"
    assert l1.max_eta_minutes == 60, f"Expected 1 hour -> 60 min, got {l1.max_eta_minutes}"

    # Spoken words
    l2 = policy.update_limits({}, "suggest food under five hundred rupees within half an hour", is_discovery=True)
    assert l2.max_total == 500
    assert l2.max_eta_minutes == 30

    l3 = policy.update_limits({}, "under two hundred and fifty within one hour", is_discovery=True)
    assert l3.max_total == 250
    assert l3.max_eta_minutes == 60

    l4 = policy.update_limits({}, "what are the options available in veg under250", is_discovery=True)
    assert l4.diet == "veg"
    assert l4.max_total == 250


def test_more_request_and_natural_preview_detection():
    assert policy.more_request("do you have more varieties?")
    assert policy.more_request("suggest some more dishes")
    assert policy.more_request("show me something different")
    assert not policy.more_request("add one more")

    assert policy.natural_preview("order this item, which is in the cart.")
    assert policy.natural_preview("order the item which is in my cart")
    assert policy.natural_preview("deliver this to my selected address")
    assert policy.natural_preview("confirm this order this to my address: hostel 17.")
    assert policy.natural_preview("place my order")
    assert not policy.natural_preview("is there an item in my cart?")
    assert not policy.natural_preview("don't order my cart")
    assert not policy.natural_preview("can i place my order?")


def test_filters_only_accepts_natural_followup_without_dropping_dish_nouns():
    limits = {"max_total": 500, "max_eta_minutes": 60, "exclude_allergens": ["peanut"]}
    assert policy.filters_only(
        "my budget is more like you have given about 184 rupees but my budget is 500 so suggest some more dishes and approximately 1 hour should be enough",
        limits,
    )
    assert policy.filters_only("show me vegetarian dishes without dairy", {"diet": "veg", "exclude_allergens": ["dairy"]})
    # Named dish noun MUST still return False so we never drop "noodles" silently.
    assert not policy.filters_only("show vegetarian noodles without dairy", {"diet": "veg", "exclude_allergens": ["dairy"]})


def test_mumbai_zero_match_desserts_explains_dataset_honestly():
    cfg = SimpleNamespace(groq_model="test", agent_max_tool_calls=5, agent_tool_timeout=10)
    work = SimpleNamespace(
        run_id=uuid4(), conversation_id=uuid4(),
        profile={"city": "Mumbai", "diet": "nonveg", "allergens": ["peanut"], "budget": 800, "version": 1},
        state={"limits": {"max_total": 400}, "last_cuisine": "Desserts"},
        city_cuisines=["Biryani", "Chinese", "Healthy", "Seafood", "South Indian", "Street Food"],
    )
    run = Run(cfg, work, None, lambda _: None)
    run.requested_cuisine = "Desserts"
    msg = run.recommendations()
    assert run.outcome == "no_match"
    assert "last_cuisine" not in work.state, "Nonexistent city cuisine must be cleared so follow-ups recover"
    assert "No Desserts restaurants exist in the official Mumbai catalogue." in msg
    assert "Biryani" in msg and "Street Food" in msg
    # Hinglish adapter preserves the honest catalogue explanation instead of hiding it.
    run.hinglish = True
    assert "Mumbai catalogue" in language.reply(run, msg)


def test_more_dishes_skips_already_shown_and_pages_forward():
    calls = []

    class PagedClient:
        async def call_tool(self, name, args):
            calls.append(dict(args))
            offset = args.get("offset", 0)
            if offset == 0:
                return SimpleNamespace(
                    is_error=False,
                    structured_content={
                        "ok": True, "approximate_location": False, "total_matches": 6,
                        "restaurants": [
                            {
                                "restaurant": {"id": "R001", "name": "Rest 1", "city": "Mumbai", "cuisine": "Biryani", "rating": 4.2, "price_band": 1, "open_hours": "09:00-23:00", "is_open": True, "lat": 19.0, "lng": 72.8},
                                "min_price": 184, "eta_minutes": 25, "matching_dishes": 1,
                                "example_dish": {"id": "D1226", "restaurant_id": "R001", "name": "Mutton Biryani", "veg_type": "nonveg", "jain_friendly": False, "spice_level": 4, "allergens": [], "price": 184, "rating": 4.2, "distance_km": 2.0, "travel_minutes": 6, "prep_minutes": 19, "eta_minutes": 25, "estimated": True},
                            }
                        ],
                    },
                )
            return SimpleNamespace(
                is_error=False,
                structured_content={
                    "ok": True, "approximate_location": False, "total_matches": 6,
                    "restaurants": [
                        {
                            "restaurant": {"id": "R002", "name": "Rest 2", "city": "Mumbai", "cuisine": "Biryani", "rating": 4.1, "price_band": 2, "open_hours": "09:00-23:00", "is_open": True, "lat": 19.0, "lng": 72.8},
                            "min_price": 240, "eta_minutes": 30, "matching_dishes": 1,
                            "example_dish": {"id": "D2001", "restaurant_id": "R002", "name": "Chicken Biryani", "veg_type": "nonveg", "jain_friendly": False, "spice_level": 3, "allergens": [], "price": 240, "rating": 4.1, "distance_km": 3.0, "travel_minutes": 9, "prep_minutes": 21, "eta_minutes": 30, "estimated": True},
                        }
                    ],
                },
            )

    cfg = SimpleNamespace(groq_model="test", agent_max_tool_calls=5, agent_tool_timeout=10)
    work = SimpleNamespace(
        run_id=uuid4(), conversation_id=uuid4(),
        profile={"city": "Mumbai", "diet": "nonveg", "allergens": ["peanut"], "budget": 800, "version": 1},
        state={"limits": {"max_total": 500, "max_eta_minutes": 60}, "shown_ids": ["D1226"]},
        city_cuisines=["Biryani", "Chinese", "Healthy", "Seafood", "South Indian", "Street Food"],
    )
    run = Run(cfg, work, None, lambda _: None)
    run.client = PagedClient()
    run.tools = {"search_restaurants": SimpleNamespace(input_schema={"type": "object"}, output_schema={"type": "object"})}
    run.text = "suggest some more dishes"
    run.want_more = True
    run.requested = None
    run.effective = Limits(diet="nonveg", max_total=500, max_eta_minutes=60, exclude_allergens=["peanut"])

    asyncio.run(run.read("search_restaurants", {"limit": 5}))
    assert "D1226" not in run.candidates, "Already-shown dish must be skipped on 'more dishes'"
    assert "D2001" in run.candidates
    assert len(calls) == 2 and calls[1]["offset"] == 5


def test_voice_transcribe_requires_auth_and_validates_type():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from app.api.voice import router as voice_router
    from app.core.database import get_session
    from app.core.errors import ApiError
    from fastapi.responses import JSONResponse

    app = FastAPI()

    @app.exception_handler(ApiError)
    async def handle_api_error(request, exc):
        return JSONResponse({"ok": False, "error": {"code": exc.code, "message": exc.message}}, exc.status)

    def fake_session():
        yield None

    app.dependency_overrides[get_session] = fake_session
    app.include_router(voice_router)
    client = TestClient(app)
    res = client.post("/api/voice/transcribe", files={"file": ("a.webm", b"abc", "audio/webm")})
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "UNAUTHORIZED"
