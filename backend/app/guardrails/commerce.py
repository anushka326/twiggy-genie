"""Pure eligibility and pricing policy used by discovery, cart and both checkout stages."""
import math
from typing import get_args

from app.core.catalogue import Allergen
from app.core.errors import ApiError
from app.models.foundation import Dish, Profile, Restaurant
from app.schemas.commerce import Estimate, Limits

# Each successive diet is a superset of the previous one.
DIETS = ("jain", "veg", "eggetarian", "nonveg")
TAGS = frozenset(get_args(Allergen))
EXTRA_APPROVAL_ABOVE = 2000


def tighten(*rules: Limits) -> Limits:
    def minimum(field):
        return min((v for rule in rules if (v := getattr(rule, field)) is not None), default=None)

    return Limits(
        min_spice=max((r.min_spice for r in rules if r.min_spice is not None), default=None),
        max_spice=minimum("max_spice"),
        diet=min((r.diet for r in rules if r.diet), key=DIETS.index, default=None),
        exclude_allergens=sorted({tag for r in rules for tag in r.exclude_allergens}),
        max_total=minimum("max_total"), max_eta_minutes=minimum("max_eta_minutes"),
    )


def policy(profile: Profile, *rules: Limits) -> Limits:
    return tighten(Limits(diet=profile.diet, exclude_allergens=profile.allergens,
                          max_total=profile.budget), *rules)


def check_restaurant(profile: Profile, restaurant: Restaurant) -> None:
    if restaurant.city != profile.city:
        raise ApiError(409, "CITY_MISMATCH", "Choose a restaurant in your delivery city.")
    if not restaurant.is_open:
        raise ApiError(409, "RESTAURANT_CLOSED", "Choose an open restaurant.")


def restriction(dish: Dish, limits: Limits) -> ApiError | None:
    if (not isinstance(dish.allergens, list) or not all(
        isinstance(tag, str) and tag in TAGS for tag in dish.allergens
    )):
        return ApiError(409, "UNKNOWN_ALLERGEN", "Cannot verify the recorded allergens.")
    conflicts = sorted(set(dish.allergens).intersection(limits.exclude_allergens))
    if conflicts:
        return ApiError(409, "ALLERGEN_CONFLICT", "Choose a dish without the excluded tags.",
                        allergens=conflicts)
    allowed = {
        "jain": dish.veg_type == "veg" and dish.jain_friendly is True,
        "veg": dish.veg_type == "veg",
        "eggetarian": dish.veg_type in ("veg", "egg"),
        "nonveg": dish.veg_type in ("veg", "egg", "nonveg"),
    }
    if not allowed.get(limits.diet, False):
        return ApiError(409, "DIET_CONFLICT", "Choose a dish compatible with your diet.")
    if ((limits.min_spice is not None and dish.spice_level < limits.min_spice)
            or (limits.max_spice is not None and dish.spice_level > limits.max_spice)):
        return ApiError(409, "SPICE_CONFLICT", "Choose a dish within the requested spice range.")
    return None


def check_total(total: int, eta: int, limits: Limits) -> None:
    if limits.max_total is not None and total > limits.max_total:
        raise ApiError(409, "BUDGET_EXCEEDED", "Reduce the quantity or choose a lower-priced dish.",
                       total=total, budget=limits.max_total, difference=total - limits.max_total)
    if limits.max_eta_minutes is not None and eta > limits.max_eta_minutes:
        raise ApiError(409, "ETA_EXCEEDED", "Choose a faster option.", eta_minutes=eta,
                       max_eta_minutes=limits.max_eta_minutes)


def travel(profile: Profile, restaurant: Restaurant, speed: int) -> tuple[float, int]:
    coordinates = (profile.lat, profile.lng, restaurant.lat, restaurant.lng)
    if any(x is None or not math.isfinite(x) or abs(x) > bound
           for x, bound in zip(coordinates, (90, 180, 90, 180), strict=True)):
        raise ApiError(409, "LOCATION_REQUIRED", "Delivery coordinates are required.")
    a, b, c, d = map(math.radians, coordinates)
    hav = math.sin((c-a)/2)**2 + math.cos(a)*math.cos(c)*math.sin((d-b)/2)**2
    distance = 2 * 6371 * math.asin(math.sqrt(min(1.0, hav)))
    return round(distance, 3), math.ceil(distance * 60 / speed)


def estimate(trip: tuple[float, int], prep: int) -> Estimate:
    distance, minutes = trip
    return Estimate(distance_km=distance, travel_minutes=minutes, prep_minutes=prep,
                    eta_minutes=minutes + prep)
