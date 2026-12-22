"""HTTP adapters. Commerce inputs never accept an owner, price or status."""
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query

from app.api.accounts import Config, Database, Reader
from app.schemas.commerce import (
    CartResult, Challenge, DishId, Edit, Filters, History, Menu, OrderResult, Placement,
    Placed, Preview, PreviewInput, RestaurantId, Search, SearchResult,
)
from app.services import accounts, cart, catalogue, checkout, orders

router = APIRouter(prefix="/api", tags=["Commerce"])


@router.get("/restaurants")
def search_restaurants(db: Database, user: Reader, config: Config,
                       filters: Annotated[Search, Query()]) -> SearchResult:
    return catalogue.search_restaurants(db, accounts.own_profile(db, user), filters,
                                        config.travel_speed_kmh)


@router.get("/restaurants/{restaurant_id}/menu")
def get_menu(restaurant_id: RestaurantId, db: Database, user: Reader, config: Config,
             filters: Annotated[Filters, Query()]) -> Menu:
    return catalogue.get_menu(db, accounts.own_profile(db, user), restaurant_id, filters,
                              config.travel_speed_kmh)


@router.get("/cart")
def view_cart(db: Database, user: Reader, config: Config) -> CartResult:
    return cart.view_cart(db, user, config.travel_speed_kmh)


@router.post("/cart/items")
def add_to_cart(data: Edit, db: Database, user: Reader, config: Config) -> CartResult:
    return cart.add_to_cart(db, user, data, config.travel_speed_kmh)


@router.delete("/cart/items/{dish_id}")
def remove_item(dish_id: DishId, db: Database, user: Reader, config: Config) -> CartResult:
    return cart.add_to_cart(db, user, Edit(dish_id=dish_id, action="remove"), config.travel_speed_kmh)


@router.delete("/cart")
def clear_cart(db: Database, user: Reader, config: Config) -> CartResult:
    return cart.clear_cart(db, user, config.travel_speed_kmh)


@router.post("/orders/preview")
def preview_order(db: Database, user: Reader, config: Config,
                  data: PreviewInput = PreviewInput()) -> Preview:
    return checkout.preview_order(db, user, data, config)


@router.post("/orders")
def place_order(data: Placement, db: Database, user: Reader, config: Config) -> Placed | Challenge:
    return checkout.place_order(db, user, data, config)


@router.get("/orders")
def order_history(db: Database, user: Reader, config: Config,
                  limit: Annotated[int, Query(ge=1, le=50)] = 20,
                  offset: Annotated[int, Query(ge=0)] = 0) -> History:
    return orders.history(db, user, config, limit, offset)


@router.get("/orders/{order_id}")
def track_order(order_id: UUID, db: Database, user: Reader, config: Config) -> OrderResult:
    return orders.track_order(db, user, order_id, config)


@router.post("/orders/{order_id}/cancel")
def cancel_order(order_id: UUID, db: Database, user: Reader, config: Config) -> OrderResult:
    return orders.cancel_order(db, user, order_id, config)
