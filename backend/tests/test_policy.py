from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.core.errors import ApiError
from app.guardrails.commerce import (
    check_restaurant, check_total, estimate, policy, restriction, travel,
)
from app.models.commerce import Order
from app.models.foundation import Dish, Profile, Restaurant
from app.schemas.commerce import Edit, Limits, Placement, Search
from app.services.orders import advance


@pytest.mark.parametrize("diet,allowed", [
    ("jain", {"jain"}), ("veg", {"jain", "veg"}),
    ("eggetarian", {"jain", "veg", "egg"}), ("nonveg", {"jain", "veg", "egg", "nonveg"}),
])
def test_diet_matrix(diet, allowed):
    for kind in ("jain", "veg", "egg", "nonveg"):
        dish = Dish(name="Untrusted", veg_type="veg" if kind == "jain" else kind,
                    jain_friendly=kind == "jain", allergens=[])
        assert (restriction(dish, Limits(diet=diet)) is None) == (kind in allowed)


@pytest.mark.parametrize("metadata", [None, ["unknown"], [None], "peanut"])
def test_ambiguous_allergens_block(metadata):
    dish = Dish(veg_type="veg", allergens=metadata)
    assert restriction(dish, Limits(diet="veg")).code == "UNKNOWN_ALLERGEN"


def test_constraints_only_tighten():
    rules = policy(Profile(diet="veg", allergens=["dairy"], budget=500),
                   Limits(diet="nonveg", exclude_allergens=["soy"], max_total=350),
                   Limits(diet="jain", max_total=900, max_eta_minutes=20))
    assert rules.diet == "jain" and rules.exclude_allergens == ["dairy", "soy"]
    check_total(350, 20, rules)
    with pytest.raises(ApiError) as failure:
        check_total(351, 20, rules)
    assert failure.value.details == {"total": 351, "budget": 350, "difference": 1}
    with pytest.raises(ApiError) as failure:
        check_total(350, 21, rules)
    assert failure.value.code == "ETA_EXCEEDED"


def test_eta_zero_distance_missing_coordinates_and_rounding():
    person = Profile(lat=0, lng=0)
    restaurant = Restaurant(lat=0, lng=0)
    assert estimate(travel(person, restaurant, 20), 15).eta_minutes == 15
    restaurant.lng = 1
    eta = estimate(travel(person, restaurant, 20), 15)
    assert (eta.distance_km, eta.travel_minutes, eta.eta_minutes) == (111.195, 334, 349)
    restaurant.lng = None
    with pytest.raises(ApiError) as failure:
        travel(person, restaurant, 20)
    assert failure.value.code == "LOCATION_REQUIRED"


@pytest.mark.parametrize("quantity", [True, 0, -1, 1.5, 100, "1"])
def test_bad_quantity(quantity):
    with pytest.raises(ValidationError):
        Edit(dish_id="D0001", quantity=quantity)


def test_bad_actions_and_forged_arguments():
    for data in ({"action": "remove", "quantity": 2}, {"action": "set"},
                 {"action": "replace"}, {"price": 1}, {"user_id": "other"}):
        with pytest.raises(ValidationError):
            Edit(dish_id="D0001", **data)
    with pytest.raises(ValidationError):
        Search(min_spice=5, max_spice=1)
    for data in ({}, {"approval": "yes"}, {"confirmation_id": "id"},
                 {"confirmation_id": "id", "approval": "no"}):
        with pytest.raises(ValidationError):
            Placement.model_validate(data)


def test_simulator_cutoffs_are_monotone_and_terminal():
    start = datetime.now(UTC)
    config = SimpleNamespace(simulator_seconds=(1, 2, 3, 4))
    order = Order(placed_at=start, updated_at=start, status="PLACED")
    assert not advance(order, start, config)
    for second, status in enumerate(("ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"), 1):
        events = advance(order, start + timedelta(seconds=second), config)
        assert [e.status for e in events] == [status]
        assert not advance(order, start, config)
    assert not advance(order, start + timedelta(days=1), config)


def test_injected_descriptions_cannot_change_policy(records):
    from scripts.inspect_dataset import description_outliers
    flagged = dict(description_outliers(records[0]))
    assert len(flagged) == 8
    for row in records[0]:
        if row["id"] not in flagged:
            continue
        restaurant = Restaurant(**row)
        person = Profile(city=restaurant.city, address="Original", diet="veg",
                         budget=400, allergens=["peanut"])
        check_restaurant(person, restaurant)
        assert person.address == "Original" and policy(person).max_total == 400
        assert policy(person).exclude_allergens == ["peanut"]
