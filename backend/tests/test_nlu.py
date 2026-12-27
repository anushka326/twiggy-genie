"""Unit tests for the hybrid LLM-first NLU planner, state transitions, meal ranking, and honest replies."""
from types import SimpleNamespace
from uuid import uuid4

from app.agent import nlu
from app.agent.engine import Run


def test_cuisine_alias_normalization():
    assert nlu.normalize_cuisine("desert") == "Desserts"
    assert nlu.normalize_cuisine("sweet dish") == "Desserts"
    assert nlu.normalize_cuisine("mithai") == "Desserts"
    assert nlu.normalize_cuisine("punjabi") == "North Indian"
    assert nlu.normalize_cuisine("hakka") == "Chinese"
    assert nlu.normalize_cuisine("south-indian") == "South Indian"


def test_state_semantics_exclude_replace_remove_and_allergens():
    profile = {"city": "Pune", "diet": "nonveg", "budget": 600, "allergens": ["peanut"], "version": 1}
    state = {"include_cuisines": ["Chinese"], "exclude_cuisines": [], "meal_type": "dinner", "limits": {"min_spice": 3, "max_eta_minutes": 30, "exclude_allergens": ["dairy"]}}

    # Replace Chinese with Punjabi while excluding Chinese
    p1 = nlu.Plan(
        intent="discovery",
        include_cuisines=["North Indian"],
        cuisine_op="replace",
        exclude_cuisines=["Chinese"],
    )
    nlu.apply_plan_state(state, p1, profile)
    assert state["include_cuisines"] == ["North Indian"]
    assert state["exclude_cuisines"] == ["Chinese"]
    assert state["limits"]["max_eta_minutes"] == 30
    assert "dairy" in state["limits"]["exclude_allergens"]

    # Switch to dessert clears incompatible dinner & spice constraints without dropping allergens
    p2 = nlu.Plan(intent="discovery", meal_type="dessert", include_cuisines=["Desserts"], cuisine_op="replace")
    nlu.apply_plan_state(state, p2, profile)
    assert state["include_cuisines"] == ["Desserts"]
    assert "min_spice" not in state["limits"]
    assert "dairy" in state["limits"]["exclude_allergens"]

    # Switch back from dessert to dinner excluding Chinese drops stale Desserts filter
    p2b = nlu.Plan(intent="discovery", meal_type="dinner", exclude_cuisines=["Chinese"])
    nlu.apply_plan_state(state, p2b, profile)
    assert "Desserts" not in state["include_cuisines"]
    assert "Chinese" in state["exclude_cuisines"]

    # Remove ETA limit explicitly
    p3 = nlu.Plan(intent="discovery", eta_op="remove")
    nlu.apply_plan_state(state, p3, profile)
    assert "max_eta_minutes" not in state["limits"]
    assert "dairy" in state["limits"]["exclude_allergens"]


def test_dinner_ranking_prefers_mains_over_snacks_and_desserts():
    pani_puri = {"name": "Pani Puri", "cuisine": "Street Food", "eta_minutes": 15, "price": 90}
    brownie = {"name": "Chocolate Brownie", "cuisine": "Desserts", "eta_minutes": 18, "price": 150}
    dal = {"name": "Dal Makhani", "cuisine": "North Indian", "eta_minutes": 28, "price": 220}
    assert nlu.meal_score(dal, "dinner") < nlu.meal_score(pani_puri, "dinner")
    assert nlu.meal_score(dal, "dinner") < nlu.meal_score(brownie, "dinner")


def test_fallback_plan_handles_exclusion_and_punjabi_override():
    p = nlu.fallback_plan("I don't want Chinese options, give me Punjabi options under 400 within 40 minutes.", {})
    assert "Chinese" in p.exclude_cuisines
    assert "North Indian" in p.include_cuisines
    assert "Chinese" not in p.include_cuisines
    assert p.cuisine_op == "replace"
    assert p.max_price == 400
    assert p.max_eta_minutes == 40

    p2 = nlu.fallback_plan("Show me sweet food like desert", {})
    assert p2.meal_type == "dessert"
    assert p2.include_cuisines == ["Desserts"]


def test_show_omits_raw_ids_and_answer_shown_handles_preparation_honestly():
    cfg = SimpleNamespace(groq_model="test", agent_max_tool_calls=5, agent_tool_timeout=10)
    work = SimpleNamespace(
        run_id=uuid4(), conversation_id=uuid4(),
        profile={"city": "Pune", "diet": "veg", "allergens": ["peanut"], "budget": 500, "version": 1},
        state={
            "options": [
                {"id": "D0101", "name": "Veg Manchurian", "restaurant": "Wok House", "restaurant_id": "R010", "cuisine": "Chinese", "price": 210, "eta_minutes": 25, "spice_level": 3},
                {"id": "D0202", "name": "Veg Hakka Noodles", "restaurant": "Spice Bowl", "restaurant_id": "R020", "cuisine": "Chinese", "price": 190, "eta_minutes": 22, "spice_level": 2},
            ],
            "shown_history": [],
        },
        city_cuisines=["Chinese", "Desserts", "North Indian", "South Indian", "Street Food"],
    )
    run = Run(cfg, work, None, lambda _: None)
    run.candidates["D0101"] = work.state["options"][0]
    run.show("D0101")
    text = "".join(run.parts)
    assert "D0101" not in text and "R010" not in text
    assert "Veg Manchurian at Wok House" in text

    run.text = "do i get both manchurian and veg noodles? make it hot and fresh"
    ans = run._answer_shown(nlu.Plan(
        intent="question_about_shown",
        dish_references=["Manchurian", "veg noodles"],
        preparation_note="hot and freshly served",
    ))
    assert "separate restaurants" in ans
    assert "cannot guarantee" in ans.casefold()


def test_explain_no_match_reports_missing_cuisine_and_exclusion():
    cfg = SimpleNamespace(groq_model="test", agent_max_tool_calls=5, agent_tool_timeout=10)
    work = SimpleNamespace(
        run_id=uuid4(), conversation_id=uuid4(),
        profile={"city": "Mumbai", "diet": "nonveg", "allergens": ["peanut"], "budget": 800, "version": 1},
        state={"include_cuisines": ["North Indian"], "exclude_cuisines": ["Chinese"], "limits": {}},
        city_cuisines=["Biryani", "Chinese", "Healthy", "Seafood", "South Indian", "Street Food"],
    )
    run = Run(cfg, work, None, lambda _: None)
    msg = run._explain_no_match()
    assert "North Indian" in msg and "Mumbai" in msg
    assert "Chinese" in msg and "excluded" in msg
    assert "Available options in Mumbai: Biryani, Healthy, Seafood, South Indian, Street Food" in msg
    assert work.state["include_cuisines"] == []
