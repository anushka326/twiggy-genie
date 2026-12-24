"""One city-bounded joined query for search. Descriptions never enter the output."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session, defer

from app.core.errors import ApiError
from app.guardrails.commerce import estimate, policy, restriction, travel
from app.models.foundation import Dish, Profile, Restaurant
from app.schemas.commerce import (
    DishView, Filters, Limits, Match, Menu, RestaurantView, Search, SearchResult,
)


def _eligible(profile: Profile, filters: Filters, speed: int, rows):
    limits = policy(profile, Limits(diet=filters.diet, max_total=filters.max_total,
                                    exclude_allergens=filters.exclude_allergens,
                                    max_eta_minutes=filters.max_eta_minutes),
                    Limits(diet="veg" if filters.veg_only else None, max_total=filters.max_price))
    trips = {}
    for restaurant, dish in rows:
        if restriction(dish, limits) or dish.price > limits.max_total:
            continue
        if restaurant.id not in trips:
            trips[restaurant.id] = travel(profile, restaurant, speed)
        timing = estimate(trips[restaurant.id], dish.prep_minutes)
        if limits.max_eta_minutes is not None and timing.eta_minutes > limits.max_eta_minutes:
            continue
        yield restaurant, DishView(
            id=dish.id, restaurant_id=dish.restaurant_id, name=dish.name, price=dish.price,
            veg_type=dish.veg_type, jain_friendly=dish.jain_friendly, allergens=dish.allergens,
            spice_level=dish.spice_level, rating=dish.rating, **timing.model_dump(),
        )


def _dishes(db: Session, filters: Filters, restaurant_id: str | None = None):
    statement = select(Restaurant, Dish).join(Dish).options(defer(Restaurant.description)).where(
        Dish.spice_level.between(filters.min_spice, filters.max_spice),
        Dish.price >= filters.min_price,
    )
    if filters.dish_id:
        requested = db.get(Dish, filters.dish_id)
        if not requested or (restaurant_id and restaurant_id != requested.restaurant_id):
            raise ApiError(404, "NOT_FOUND", "Dish not found on this menu.")
        statement = statement.where(Dish.id == filters.dish_id)
    if filters.dish_name:
        statement = statement.where(Dish.name.icontains(filters.dish_name, autoescape=True))
    if filters.query:
        match = Dish.name.icontains(filters.query, autoescape=True)
        if not restaurant_id:
            match = match | Restaurant.name.icontains(filters.query, autoescape=True)
        statement = statement.where(match)
    return statement.order_by(Restaurant.id, Dish.id)


def search_restaurants(db: Session, profile: Profile, filters: Search, speed: int) -> SearchResult:
    if filters.city and filters.city != profile.city:
        raise ApiError(409, "CITY_MISMATCH", "Search within your profile city.")
    stmt = _dishes(db, filters).where(Restaurant.city == profile.city,
                                      Restaurant.rating >= filters.min_rating)
    if filters.cuisine:
        stmt = stmt.where(func.lower(Restaurant.cuisine) == filters.cuisine.lower())
    if filters.restaurant_name:
        stmt = stmt.where(Restaurant.name.icontains(filters.restaurant_name, autoescape=True))
    if filters.is_open is not None:
        stmt = stmt.where(Restaurant.is_open.is_(filters.is_open))
    elif filters.open_only:
        stmt = stmt.where(Restaurant.is_open.is_(True))
    matches = {}
    for restaurant, dish in _eligible(profile, filters, speed, db.execute(stmt)):
        if restaurant.id not in matches:
            matches[restaurant.id] = Match(
                restaurant=RestaurantView.model_validate(restaurant), min_price=dish.price,
                eta_minutes=dish.eta_minutes, matching_dishes=0, example_dish=dish,
            )
        match = matches[restaurant.id]
        match.min_price = min(match.min_price, dish.price)
        match.eta_minutes = min(match.eta_minutes, dish.eta_minutes)
        match.matching_dishes += 1
        if dish.price < match.example_dish.price:
            match.example_dish = dish
    key = {"rating": lambda m: -m.restaurant.rating, "price": lambda m: m.min_price,
           "eta": lambda m: m.eta_minutes,
           "distance": lambda m: m.example_dish.distance_km}[filters.sort]
    ranked = sorted(matches.values(), key=lambda m: (key(m), m.restaurant.id))
    return SearchResult(restaurants=ranked[filters.offset:filters.offset + filters.limit],
                        total_matches=len(ranked), approximate_location=profile.approximate_location)


def get_menu(db: Session, profile: Profile, restaurant_id: str, filters: Filters, speed: int) -> Menu:
    restaurant = db.get(Restaurant, restaurant_id, options=[defer(Restaurant.description)])
    if not restaurant:
        raise ApiError(404, "NOT_FOUND", "Restaurant not found.")
    if restaurant.city != profile.city:
        raise ApiError(409, "CITY_MISMATCH", "Choose a restaurant in your city.")
    stmt = _dishes(db, filters, restaurant_id).where(Restaurant.id == restaurant_id)
    dishes = [dish for _, dish in _eligible(profile, filters, speed, db.execute(stmt))]
    return Menu(restaurant=RestaurantView.model_validate(restaurant), dishes=dishes,
                distance_km=dishes[0].distance_km if dishes else travel(profile, restaurant, speed)[0],
                eta_minutes=min((dish.eta_minutes for dish in dishes), default=None),
                approximate_location=profile.approximate_location)
