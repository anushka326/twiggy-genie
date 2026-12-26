"""Phase 10 regression tests covering BUG-03..BUG-07 (pure unit + policy + agent guards, zero DB/Groq)."""
import pytest

from app.agent import language, policy
from app.schemas.commerce import Limits


@pytest.mark.parametrize("query,expected_max,expected_diet,expected_spice", [
    ("Suggest some spicy vegetarian dishes under ₹250.", 250, "veg", 3),
    ("Suggest some spicy vegetarian dishes under ₹350.", 350, "veg", 3),
    ("Show me vegetarian food under 200.", 200, "veg", None),
    ("Find food for less than 500 rupees.", 500, None, None),
    ("Show me 5 dishes under ₹250.", 250, None, None),
    ("Show me 3 spicy dishes under ₹350.", 350, None, 3),
    ("Koi spicy veg dish ₹250 ke andar dikhao.", 250, "veg", 3),
    ("Koi spicy veg dish ₹1,250 ke andar dikhao.", 1250, "veg", 3),
    ("Koi veg dish 250/- ke andar dikhao.", 250, "veg", None),
    ("कोई शाकाहारी खाना 300 रुपये के अंदर दिखाओ।", 300, "veg", None),
])
def test_bug03_explicit_constraints_stay_distinct(query, expected_max, expected_diet, expected_spice):
    text, hinglish, op = language.normalize(query.strip().casefold())
    assert op is None
    assert policy.quantity(text) is None, f"Result limit/budget misparsed as quantity for {query!r}"
    state = {}
    limits = policy.update_limits(state, text, is_discovery=True)
    assert limits.max_total == expected_max
    assert limits.diet == expected_diet
    assert limits.min_spice == expected_spice


def test_discovery_replaces_stale_search_limits_without_dropping_allergens():
    state = {}
    policy.update_limits(state, "suggest spicy vegetarian dishes under 250 without peanut", is_discovery=True)
    assert state["limits"] == {"diet": "veg", "max_total": 250, "min_spice": 3, "exclude_allergens": ["peanut"]}

    # Follow-up request raising search cap to 350 updates max_total while preserving peanut exclusion.
    l2 = policy.update_limits(state, "suggest some spicy vegetarian dishes under 350", is_discovery=True)
    assert l2.max_total == 350
    assert l2.exclude_allergens == ["peanut"]
    assert l2.min_spice == 3

    # Follow-up dessert search clears stale min_spice while keeping peanut exclusion.
    l3 = policy.update_limits(state, "suggest a sweetdish under 400", is_discovery=True)
    assert l3.max_total == 400
    assert l3.min_spice is None
    assert l3.exclude_allergens == ["peanut"]


def test_bug05_bug06_named_search_and_category_mapping():
    # "from pune with the special dessert under 400" must NOT become restaurant_name="pune with..."
    assert policy.named_search("any restaurant from pune with the special dessert under 400") == (None, None)
    assert policy.named_search("find a vegetarian dosa at chaat hub 1 under 500") == ("chaat hub 1", "dosa")

    assert policy.category("suggest a sweetdish under 400")[0] == "Desserts"
    assert policy.category("show me desserts under ₹300")[0] == "Desserts"
    assert policy.category("find sweet dishes in pune")[0] == "Desserts"
    assert policy.category("mujhe kuch meetha khana hai")[0] == "Desserts"
    assert policy.category("koi mithai 200 ke andar dikhao")[0] == "Desserts"
    assert policy.category("show me some snacks for the evening")[0] == "Street Food"
    assert policy.category("do you have ice cream or cold drinks?")[0] == "unsupported"


def test_bug07_hindi_hinglish_corrections_not_cancelled():
    cases = [
        ("कोई मीठी चटपटी डिश दिखाओ अंदर 300", "Desserts", 300, None),
        ("अच्छा चलो चटपटी नहीं सिर्फ मीठी डिश दिखाओ अंदर 300 लाइक हल्दीराम और जो यू कैन नो था", "Desserts", 300, None),
        ("Spicy nahi, sweet dish dikhao.", "Desserts", None, None),
        ("Chicken nahi, veg dikhao.", None, None, "veg"),
        ("Peanut wala nahi chahiye.", None, None, None),
        ("300 nahi, 200 ke andar dikhao.", None, 200, None),
    ]
    for raw, expect_cuisine, expect_max, expect_diet in cases:
        norm, hinglish, op = language.normalize(raw.strip().casefold())
        assert hinglish and op is None and norm != "no", f"Wrongly treated as refusal: {raw!r} -> {norm!r}"
        if expect_cuisine:
            assert policy.category(norm)[0] == expect_cuisine, f"{raw!r} -> {norm!r}"
        limits = policy.update_limits({}, norm, is_discovery=True)
        if expect_max is not None:
            assert limits.max_total == expect_max, f"{raw!r} -> {norm!r} -> {limits}"
        if expect_diet is not None:
            assert limits.diet == expect_diet, f"{raw!r} -> {norm!r} -> {limits}"
        if "peanut" in raw.casefold():
            assert "peanut" in limits.exclude_allergens

    # True refusals and cancellation refusals must remain "no".
    assert language.normalize("nahi")[0] == "no"
    assert language.normalize("haan nahi")[0] == "ambiguous approval"
    assert language.normalize("order cancel mat karo")[0] == "no"
    assert language.normalize("nahi, mat karo")[0] == "no"


def test_bug03_quantity_does_not_capture_rupee_amounts():
    assert policy.quantity("find food for 250") is None
    assert policy.quantity("find food for 500 rupees") is None
    assert policy.quantity("show me 5 dishes under 250") is None
    assert policy.quantity("make it 2") == 2
    assert policy.quantity("add 3") == 3
    assert policy.quantity("food for 4 people") == 4


def test_bug04_belt_and_suspenders_filters_allergens_and_diet():
    from app.agent.engine import Run
    from app.core.config import Settings
    from types import SimpleNamespace
    import asyncio
    from uuid import uuid4

    # Mock MCP returning an unfiltered peanut dish AND a safe veg dish for a nonveg+peanut-allergic user asking for veg.
    class FakeClient:
        async def call_tool(self, name, args):
            return SimpleNamespace(
                is_error=False,
                structured_content={
                    "ok": True,
                    "approximate_location": False,
                    "total_matches": 2,
                    "restaurants": [
                        {
                            "restaurant": {"id": "R005", "name": "Spice Test", "city": "Pune", "cuisine": "Street Food", "rating": 4.2, "price_band": 1, "open_hours": "09:00-23:00", "is_open": True, "lat": 18.52, "lng": 73.85},
                            "min_price": 114, "eta_minutes": 15, "matching_dishes": 1,
                            "example_dish": {"id": "D0106", "restaurant_id": "R005", "name": "Bhel Puri", "veg_type": "veg", "jain_friendly": False, "spice_level": 3, "allergens": ["peanut"], "price": 114, "rating": 4.0, "distance_km": 1.0, "travel_minutes": 3, "prep_minutes": 12, "eta_minutes": 15, "estimated": True},
                        },
                        {
                            "restaurant": {"id": "R059", "name": "Grill Cafe 59", "city": "Pune", "cuisine": "Chinese", "rating": 4.0, "price_band": 2, "open_hours": "09:00-23:00", "is_open": True, "lat": 18.52, "lng": 73.85},
                            "min_price": 184, "eta_minutes": 20, "matching_dishes": 1,
                            "example_dish": {"id": "D1451", "restaurant_id": "R059", "name": "Schezwan Fried Rice", "veg_type": "veg", "jain_friendly": False, "spice_level": 5, "allergens": ["soy"], "price": 184, "rating": 3.8, "distance_km": 2.0, "travel_minutes": 6, "prep_minutes": 14, "eta_minutes": 20, "estimated": True},
                        },
                    ],
                },
            )

    cfg = SimpleNamespace(groq_model="test", agent_max_tool_calls=5, agent_tool_timeout=10)
    work = SimpleNamespace(
        run_id=uuid4(), conversation_id=uuid4(),
        profile={"city": "Pune", "diet": "nonveg", "allergens": ["peanut"], "budget": 500, "version": 1},
        state={"limits": {"diet": "veg", "max_total": 250, "min_spice": 3}},
    )
    run = Run(cfg, work, None, lambda _: None)
    run.client = FakeClient()
    run.tools = {
        "search_restaurants": SimpleNamespace(
            input_schema={"type": "object"},
            output_schema={"type": "object"},
        )
    }
    run.text = "suggest some spicy vegetarian dishes under 250"
    run.effective = Limits(diet="veg", max_total=250, min_spice=3, exclude_allergens=["peanut"])
    run.requested = None

    # Pass a hallucinated max_price=5 matching limit=5 — engine MUST strip it!
    asyncio.run(run.read("search_restaurants", {"diet": "veg", "limit": 5, "max_price": 5, "min_spice": 3}))
    assert "D0106" not in run.candidates, "Peanut-conflicting dish must NEVER enter candidates"
    assert "D1451" in run.candidates
    sent_args = run.metrics["tools"][0]["arguments"]
    assert "max_price" not in sent_args, f"Hallucinated max_price=5 leaked into MCP call: {sent_args}"
    assert sent_args["limits"]["max_total"] == 250
