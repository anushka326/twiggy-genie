"""Phase 12 stabilization regression tests: hard-constraint validator covering all critical failures."""
import asyncio
from types import SimpleNamespace
from uuid import uuid4

from app.agent import nlu
from app.agent.engine import Run
from app.schemas.commerce import Limits


def _rest(rid="R001", name="Spice House", cuisine="North Indian", is_open=True):
    return {"id": rid, "name": name, "cuisine": cuisine, "city": "Pune", "is_open": is_open}


def _dish(did="D0001", name="Butter Chicken", veg_type="nonveg", spice=4, price=280, eta=25, allergens=None, jain=False):
    return {
        "id": did, "name": name, "veg_type": veg_type, "spice_level": spice,
        "price": price, "eta_minutes": eta, "allergens": allergens if allergens is not None else [],
        "jain_friendly": jain, "restaurant_id": "R001",
    }


def test_01_nonveg_spicy_dinner_rejects_veg_egg_and_mild():
    profile = {"city": "Pune", "diet": "nonveg", "budget": 1000, "allergens": [], "version": 1}
    state = {"require_nonveg": True, "limits": {"min_spice": 3, "max_total": 1000}}
    assert nlu.validate_candidate(_rest(), _dish(name="Butter Chicken", veg_type="nonveg", spice=4), state, profile)
    assert not nlu.validate_candidate(_rest(), _dish(name="Dal Makhani", veg_type="veg", spice=4), state, profile)
    assert not nlu.validate_candidate(_rest(), _dish(name="Schezwan Fried Rice", veg_type="veg", spice=4), state, profile)
    assert not nlu.validate_candidate(_rest(), _dish(name="Egg Fried Rice", veg_type="egg", spice=4), state, profile)
    assert not nlu.validate_candidate(_rest(), _dish(name="Chicken Tikka", veg_type="nonveg", spice=1), state, profile)


def test_02_veg_starters_reject_nonveg_and_desserts():
    profile = {"city": "Pune", "diet": "veg", "budget": 500, "allergens": [], "version": 1}
    state = {"limits": {"diet": "veg", "max_total": 500}}
    assert nlu.validate_candidate(_rest(cuisine="Chinese"), _dish(name="Veg Manchurian", veg_type="veg"), state, profile, dish_category="starter")
    assert not nlu.validate_candidate(_rest(cuisine="Street Food"), _dish(name="Chicken Kathi Roll", veg_type="nonveg"), state, profile, dish_category="starter")
    assert not nlu.validate_candidate(_rest(cuisine="Desserts"), _dish(name="Gulab Jamun", veg_type="veg"), state, profile, dish_category="starter")
    assert not nlu.validate_candidate(_rest(cuisine="Desserts"), _dish(name="Peanut Chikki", veg_type="veg", allergens=["peanut"]), state, profile, dish_category="starter")


def test_03_biryani_and_spelling_variants_not_cuisine_locked():
    fb = nlu.fallback_plan("Show me chicken biryani", {})
    assert fb.dish_category == "biryani"
    assert "Biryani" not in fb.include_cuisines
    assert nlu.normalize_dish_spelling("shwarma") == "shawarma"
    assert nlu.normalize_dish_spelling("chat pata") == "chatpata"
    assert nlu.normalize_dish_spelling("biriyani") == "biryani"
    profile = {"city": "Pune", "diet": "nonveg", "budget": 500, "allergens": [], "version": 1}
    state = {}
    assert nlu.validate_candidate(_rest(cuisine="North Indian"), _dish(name="Chicken Biryani"), state, profile, required_terms=["chicken biryani", "mutton biryani"])
    assert nlu.validate_candidate(_rest(cuisine="North Indian"), _dish(name="Mutton Biryani"), state, profile, required_terms=["chicken biryani", "mutton biryani"])
    assert not nlu.validate_candidate(_rest(cuisine="North Indian"), _dish(name="Dal Makhani", veg_type="veg"), state, profile, required_terms=["chicken biryani", "mutton biryani"])


def test_04_to_07_strict_dish_categories_reject_unrelated_fallbacks():
    profile = {"city": "Pune", "diet": "nonveg", "budget": 800, "allergens": [], "version": 1}
    state = {}
    # Shawarma never matches Bhel Puri
    assert not nlu.validate_candidate(_rest(cuisine="Street Food"), _dish(name="Bhel Puri", veg_type="veg"), state, profile, dish_category="shawarma")
    # Pav never matches Pani Puri
    assert nlu.validate_candidate(_rest(cuisine="Street Food"), _dish(name="Pav Bhaji", veg_type="veg"), state, profile, dish_category="pav")
    assert not nlu.validate_candidate(_rest(cuisine="Street Food"), _dish(name="Pani Puri", veg_type="veg"), state, profile, dish_category="pav")
    # Roti never matches rice, noodles, or paratha
    assert not nlu.validate_candidate(_rest(cuisine="North Indian"), _dish(name="Jeera Rice", veg_type="veg"), state, profile, dish_category="roti")
    assert not nlu.validate_candidate(_rest(cuisine="Chinese"), _dish(name="Veg Hakka Noodles", veg_type="veg"), state, profile, dish_category="roti")
    assert not nlu.validate_candidate(_rest(cuisine="North Indian"), _dish(name="Aloo Paratha", veg_type="veg"), state, profile, dish_category="roti")
    # Thali never matches Jeera Rice
    assert nlu.validate_candidate(_rest(cuisine="Seafood"), _dish(name="Veg Thali (Coastal)", veg_type="veg"), state, profile, dish_category="thali")
    assert not nlu.validate_candidate(_rest(cuisine="North Indian"), _dish(name="Jeera Rice", veg_type="veg"), state, profile, dish_category="thali")


def test_09_10_11_exclude_chinese_exact_restaurant_and_no_repeat():
    profile = {"city": "Pune", "diet": "nonveg", "budget": 800, "allergens": [], "version": 1}
    state = {"exclude_cuisines": ["Chinese"]}
    assert not nlu.validate_candidate(_rest(cuisine="Chinese"), _dish(name="Chilli Paneer", veg_type="veg"), state, profile)
    assert nlu.validate_candidate(_rest(rid="R101", name="Dosa Darbar 101", cuisine="South Indian"), _dish(name="Masala Dosa", veg_type="veg"), state, profile, exact_restaurant_id="R101")
    assert not nlu.validate_candidate(_rest(rid="R053", name="Dosa Cafe 53", cuisine="Street Food"), _dish(name="Chicken Kathi Roll"), state, profile, exact_restaurant_id="R101")
    assert not nlu.validate_candidate(_rest(), _dish(did="D0001"), state, profile, exclude_ids={"D0001"})


def test_12_allergies_persist_across_cuisine_budget_and_nonveg_turns():
    profile = {"city": "Pune", "diet": "nonveg", "budget": 800, "allergens": [], "version": 1}
    state = {"limits": {"exclude_allergens": ["dairy", "egg", "peanut"]}}
    p = nlu.Plan(intent="discovery", include_cuisines=["North Indian"], cuisine_op="replace", budget_op="set", max_price=1500, require_nonveg=True)
    nlu.apply_plan_state(state, p, profile)
    assert state["limits"]["exclude_allergens"] == ["dairy", "egg", "peanut"]
    assert not nlu.validate_candidate(_rest(), _dish(allergens=["dairy"]), state, profile)
    assert not nlu.validate_candidate(_rest(), _dish(allergens=["egg"]), state, profile)
    assert not nlu.validate_candidate(_rest(), _dish(allergens=["peanut"]), state, profile)
    assert nlu.validate_candidate(_rest(), _dish(allergens=[]), state, profile)


def test_13_yes_please_answers_pending_question_instead_of_checkout_error():
    cfg = SimpleNamespace(groq_model="test", agent_max_tool_calls=5, agent_tool_timeout=10)
    work = SimpleNamespace(
        run_id=uuid4(), conversation_id=uuid4(), event_id=uuid4(),
        message="Yes please", reply=None, pending=None,
        profile={"city": "Pune", "diet": "veg", "allergens": ["peanut"], "budget": 500, "version": 1},
        state={"pending_question": {"kind": "raise_budget_or_cuisine"}, "limits": {"max_total": 300}},
        city_cuisines=["Chinese", "Desserts", "North Indian", "South Indian", "Street Food"],
    )
    run = Run(cfg, work, None, lambda _: None)
    ans = asyncio.run(run.route())
    assert run.outcome == "clarification"
    assert "budget" in ans.casefold() and "cuisine" in ans.casefold()
    assert "pending_question" not in work.state


def test_14_budget_increase_clears_shown_ids_without_touching_profile():
    profile = {"city": "Pune", "diet": "nonveg", "budget": 500, "allergens": [], "version": 1}
    state = {"limits": {"max_total": 300}, "shown_ids": ["D0001", "D0002"]}
    nlu.apply_plan_state(state, nlu.Plan(intent="discovery", budget_op="set", max_price=1500), profile)
    assert state["limits"]["max_total"] == 1500
    assert state["shown_ids"] == []
    assert profile["budget"] == 500


def test_16_fallback_plan_handles_exact_restaurant_and_categories():
    p1 = nlu.fallback_plan("More options from Dosa Darbar 101", {})
    assert p1.restaurant_name == "dosa darbar 101"
    p2 = nlu.fallback_plan("Show me vegetarian starter under 500", {})
    assert p2.dish_category == "starter" and p2.diet == "veg" and p2.max_price == 500
    p3 = nlu.fallback_plan("I want shwarma under 300", {})
    assert p3.dish_category == "shawarma" and "shawarma" in p3.dish_terms
