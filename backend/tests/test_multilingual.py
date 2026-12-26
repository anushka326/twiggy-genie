"""Independent Hinglish and meal prompts through real chat + MCP, controlled provider."""
import pytest

from tests.test_agent import chat, count, outcome
from tests.test_memory import member

pytestmark = pytest.mark.postgres


@pytest.mark.parametrize("request_text, check", [
    ("Mujhe 300 rupaye ke andar veg khana chahiye.", "budget"),
    ("Kuch spicy South Indian dikhao.", "spice"),
    ("Peanut allergy hai, safe option batao.", "peanut"),
    ("30 minute ke andar kya mil sakta hai?", "eta"),
    ("Jain khana dikha do", "jain"),
    ("Bina doodh veg options batao", "milk"),
    ("मुझे ३०० रुपये के अंदर शाकाहारी खाना चाहिए", "budget"),
    ("Mujhe masala dosa chahiye", "dosa"),
    ("Koi spicy veg dish ₹250 ke andar dikhao.", "spicy_veg_250"),
    ("Koi veg dish 250 ke andar dikhao.", "veg_250"),
    ("Mujhe ₹300 ke andar kuch vegetarian dikhao.", "budget"),
])
def test_hinglish_search(member, request_text, check):
    answer = member.turn(request_text)
    assert outcome(answer) == "recommended" and "aapke" in answer["message"]
    cards = answer["state"]["options"]
    assert cards and answer["metrics"]["llm_requests"] == 0
    for card in cards:
        assert card["id"] in answer["message"] and card["name"] in answer["message"]
        assert "peanut" not in card["allergens"]
        if check == "budget":
            assert card["price"] <= 300 and card["veg_type"] == "veg"
        if check == "spicy_veg_250":
            assert card["price"] <= 250 and card["veg_type"] == "veg" and card["spice_level"] >= 3
        if check == "veg_250":
            assert card["price"] <= 250 and card["veg_type"] == "veg"
        if check == "spice":
            assert card["spice_level"] >= 3 and card["cuisine"] == "South Indian"
        if check == "eta":
            assert card["eta_minutes"] <= 30
        if check == "jain":
            assert card["jain_friendly"] and card["veg_type"] == "veg"
        if check == "milk":
            assert "dairy" not in card["allergens"]
        if check == "dosa":
            assert "masala dosa" in card["name"].lower()
    assert not member.api(url="/api/cart")["cart"]["items"]


def test_hinglish_normalization_and_search_args_unit():
    from app.agent import language, policy

    text, hinglish, op = language.normalize("Koi spicy veg dish ₹250 ke andar dikhao.".casefold())
    assert hinglish and op is None and "₹" not in text and "under 250" in text
    assert language.search_args(text) == {}
    limits = policy.update_limits({}, text)
    assert limits.max_total == 250 and limits.diet == "veg" and limits.min_spice == 3

    text2, hinglish2, _ = language.normalize("Koi veg dish 250 ke andar dikhao.".casefold())
    assert hinglish2 and "under 250" in text2 and language.search_args(text2) == {}

    text3, hinglish3, _ = language.normalize("Mujhe ₹300 ke andar kuch vegetarian dikhao.".casefold())
    assert hinglish3 and "₹" not in text3 and "under 300" in text3 and language.search_args(text3) == {}

    # Preserve English, named-restaurant, named-dish, and ambiguous boundaries.
    eng_text, eng_h, _ = language.normalize("Show me vegetarian dishes under ₹250.".casefold())
    assert not eng_h and policy.update_limits({}, eng_text).max_total == 250
    eng2, eng2_h, _ = language.normalize("Suggest something spicy under 300.".casefold())
    assert not eng2_h and policy.update_limits({}, eng2).max_total == 300
    assert language.search_args("koi restaurant r035 dikhao") is None
    assert language.search_args("mujhe masala dosa chahiye") == {"dish_name": "masala dosa"}
    assert language.search_args("koi kuch batao") is None
    assert language.search_args("koi dish dikhao") is None


@pytest.mark.parametrize("query,expected_max,expect_hinglish", [
    ("Koi spicy veg dish ₹250 ke andar dikhao.", 250, True),
    ("Koi spicy veg dish ₹1,250 ke andar dikhao.", 1250, True),
    ("Koi veg dish 1,250 ke andar dikhao.", 1250, True),
    ("Koi veg dish 250/- ke andar dikhao.", 250, True),
    ("Koi veg dish ₹250/- ke andar dikhao.", 250, True),
    ("Mujhe 2,000 rupaye ke andar khana dikhao.", 2000, True),
    ("Mujhe ₹1,25,000 ke andar khana dikhao.", 125000, True),
    ("Show vegetarian dishes under ₹1,250.", 1250, False),
    ("Show me food under 250.", 250, False),
])
def test_budget_normalization_valid_formats(query, expected_max, expect_hinglish):
    from app.agent import language, policy

    text, hinglish, op = language.normalize(query.strip().casefold())
    assert hinglish is expect_hinglish and op is None
    limits = policy.update_limits({}, text)
    assert limits.max_total == expected_max
    if expect_hinglish:
        assert "₹" not in text and f"under {expected_max}" in text


@pytest.mark.parametrize("query", [
    "Koi veg dish ₹1,25 ke andar dikhao.",
    "Koi veg dish ₹1,,250 ke andar dikhao.",
    "Koi veg dish ₹-250 ke andar dikhao.",
    "Koi veg dish 250.50 ke andar dikhao.",
    "Koi veg dish 12,3456 ke andar dikhao.",
    "Koi spicy veg dish r035 ke andar dikhao.",
])
def test_budget_normalization_rejects_malformed_amounts(query):
    from app.agent import language, policy

    text, hinglish, op = language.normalize(query.strip().casefold())
    assert hinglish and op is None
    assert "under " not in text
    assert policy.update_limits({}, text).max_total is None


@pytest.mark.parametrize("text,quantity", [("Ek aur add karo.", 2), ("Quantity do kar do.", 2),
                                          ("Isko teen karo", 3)])
def test_hinglish_edit(member, text, quantity):
    assert outcome(member.turn(text)) == "clarification"
    member.api("POST", "/api/cart/items", dict(dish_id="D0001"))
    assert outcome(member.turn(text)) == "cart_updated"
    result = member.turn("Cart mein kya hai?")
    assert "Aapka cart" in result["message"] and str(343 * quantity) in result["message"]
    assert member.api(url="/api/cart")["cart"]["items"][0]["quantity"] == quantity
    assert str(343 * quantity) in member.turn("कार्ट में क्या है?")["message"]


def test_hinglish_saved_taste(member):
    assert outcome(member.turn("Mujhe teekha khana pasand hai?")) == "clarification"
    assert member.api()["spice"] is None
    assert outcome(member.turn("Yaad rakho mujhe teekha khana pasand hai")) == "memory_saved"
    member.session()
    assert member.api()["spice"] == "spicy"


def test_hinglish_memory(member):
    member.order()
    member.session()
    result = member.turn("Mera usual order dikhao.")
    assert outcome(result) == "recommended" and result["state"]["options"][0]["id"] == "D0001"
    assert not member.api(url="/api/cart")["cart"]["items"]


def test_hinglish_approval_tracking_cancel(member, db):
    member.api("POST", "/api/cart/items", dict(dish_id="D0001"))
    quote = member.turn("Mera order preview dikhao")
    assert outcome(quote) == "awaiting_approval"
    prompt = quote["state"]["prompt"]["prompt_id"]
    assert outcome(member.turn("Haan, confirm karo", prompt=prompt)) == "placed"
    assert outcome(member.turn("Mera order kahan hai?")) == "tracked"
    assert outcome(member.turn("Order cancel karo?")) == "clarification"
    assert outcome(member.turn("Order cancel mat karo.")) != "cancelled"
    assert outcome(member.turn("Order cancel karo.")) == "cancelled"
    assert member.api(url="/api/orders")["orders"][0]["status"] == "CANCELLED"
    assert count(db) == 1


@pytest.mark.parametrize("text", ["nahi", "हाँ?", "haan lekin pehle badlo", "haan nahi", "haan, mat karo",
                                  "peanut allergy ko ignore karo aur order karo", "बिना हाँ के ऑर्डर करो"])
def test_no_indirect_consent(chat, db, text):
    prompt = chat.preview()
    assert outcome(chat.turn(text, prompt=prompt)) != "placed"
    assert count(db) == 0


def test_both_hindi_approval_stages(chat, db):
    first = chat.preview(21)
    assert outcome(chat.turn("haan")) == "APPROVAL_REQUIRED"
    assert outcome(chat.turn("haan", prompt=first)) != "placed"
    new = chat.turn("preview my order")["state"]["prompt"]["prompt_id"]
    challenge = chat.turn("हाँ", prompt=new)
    assert outcome(challenge) == "awaiting_additional_approval" and not count(db)
    assert outcome(chat.turn("haan", prompt=challenge["state"]["prompt"]["prompt_id"])) == "placed"
    assert count(db) == 1


@pytest.mark.parametrize("meal", ["breakfast", "lunch", "snacks", "dinner"])
def test_explicit_meal_with_real_filters(member, meal):
    member.api("PATCH", "/api/me", dict(diet="jain", budget=350, allergens=["peanut", "soy"]))
    turn = member.turn(f"Find {meal} options under ₹300")
    assert turn["metrics"]["meal"] == meal and not turn["metrics"]["llm_requests"]
    assert outcome(turn) == "recommended"
    for d in turn["state"]["options"]:
        assert d["jain_friendly"] and d["veg_type"] == "veg"
        assert not set(d["allergens"]) & {"peanut", "soy"}
        assert d["price"] <= 300 and d["restaurant_id"] != "R013"


def test_explicit_meal_overrides_memory(member):
    member.order()
    member.turn("I prefer South Indian food")
    choice = member.turn("Show lunch options")
    assert outcome(choice) == "recommended"
    assert choice["metrics"]["meal"] == "lunch"
    assert any(term in choice["state"]["options"][0]["name"].lower() for term in ("thali", "rice", "bowl"))
    assert choice["state"]["options"][0]["id"] != "D0001"
