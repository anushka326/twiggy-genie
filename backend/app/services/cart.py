"""All cart writers take the owner's profile lock first, including first-cart creation."""
from hashlib import sha256

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session, defer

from app.core.errors import ApiError
from app.guardrails.commerce import (
    check_restaurant, check_total, estimate, policy, restriction, tighten, travel,
)
from app.models.commerce import ACTIVE, Cart, CartItem, CartRequest, Confirmation
from app.models.foundation import Dish, Profile, Restaurant, User
from app.schemas.commerce import CartResult, CartView, Edit, Limits, Line


def digest(value: str) -> str:
    return sha256(value.encode()).hexdigest()


def invalidate(db: Session, owner_id) -> None:
    db.execute(update(Confirmation).where(
        Confirmation.user_id == owner_id, Confirmation.stage.in_(ACTIVE),
    ).values(stage="invalidated", challenge_digest=None))


class Basket:
    """Request-local view under the owner's lock. The calling service owns commit."""

    def __init__(self, db: Session, user: User, speed: int):
        self.db = db
        self.speed = speed
        self.profile = db.get(Profile, user.id, with_for_update=True, populate_existing=True)
        if not self.profile:
            raise ApiError(404, "NOT_FOUND", "Profile unavailable.")
        self.cart = db.scalar(select(Cart).where(Cart.user_id == user.id).with_for_update()
                              .execution_options(populate_existing=True))
        self.quantities = {}
        if self.cart is None:
            self.cart = Cart(user_id=user.id, version=0, limits={})
        elif self.cart.restaurant_id:
            self.quantities = dict(db.execute(
                select(CartItem.dish_id, CartItem.quantity).where(CartItem.cart_id == self.cart.id)
                .order_by(CartItem.dish_id).with_for_update()
            ).all())
        self.rules = Limits.model_validate(self.cart.limits)
        self.restaurant = None

    def edit(self, change: Edit) -> None:
        qty = self.quantities
        key = change.dish_id
        if change.action == "add":
            qty[key] = qty.get(key, 0) + (change.quantity or 1)
        else:
            previous = change.replace_dish_id if change.action == "replace" else key
            if previous not in qty:
                raise ApiError(404, "NOT_FOUND", "Choose an existing line in your cart.")
            old = qty.pop(previous)
            if change.action != "remove":
                qty[key] = qty.get(key, 0) + (change.quantity or old)
        if qty.get(key, 0) > 99:
            raise ApiError(409, "EDIT_CONFLICT", "A cart line can contain at most 99 units.")
        self.rules = tighten(self.rules, change.limits) if qty else Limits()

    def quote(self, *, allow_blocked: bool = False) -> CartView:
        profile = self.profile
        effective = policy(profile, self.rules)
        items = []
        timing = None
        blocked = None
        if self.quantities:
            dishes = self.db.scalars(
                select(Dish).where(Dish.id.in_(self.quantities)).order_by(Dish.id)
                .with_for_update(read=True).execution_options(populate_existing=True)
            ).all()
            if len(dishes) != len(self.quantities):
                raise ApiError(404, "NOT_FOUND", "Dish not found.")
            parents = {dish.restaurant_id for dish in dishes}
            if len(parents) != 1 or (self.cart.restaurant_id and self.cart.restaurant_id not in parents):
                raise ApiError(409, "MIXED_RESTAURANTS", "Clear the cart before switching restaurants.")
            self.restaurant = self.db.scalar(
                select(Restaurant).options(defer(Restaurant.description))
                .where(Restaurant.id == dishes[0].restaurant_id)
                .with_for_update(read=True).execution_options(populate_existing=True)
            )
            if not self.restaurant:
                raise ApiError(404, "NOT_FOUND", "Restaurant not found.")
            for dish in dishes:
                quantity = self.quantities[dish.id]
                items.append(Line(dish_id=dish.id, name=dish.name, quantity=quantity,
                                  unit_price=dish.price, subtotal=dish.price * quantity,
                                  veg_type=dish.veg_type, jain_friendly=dish.jain_friendly,
                                  allergens=dish.allergens))
            timing = estimate(travel(profile, self.restaurant, self.speed),
                              max(d.prep_minutes for d in dishes))
            try:
                check_restaurant(profile, self.restaurant)
                for dish in dishes:
                    violation = restriction(dish, effective)
                    if violation:
                        raise violation
                check_total(sum(i.subtotal for i in items), timing.eta_minutes, effective)
            except ApiError as exc:
                if not allow_blocked:
                    raise
                # Users can view and remove stale lines after a closure or profile edit.
                blocked = exc.code
        total = sum(item.subtotal for item in items)
        return CartView(version=self.cart.version, items=items, subtotal=total, total=total,
                        restaurant_id=self.restaurant.id if items else None, limits=effective,
                        eta_minutes=timing.eta_minutes if timing else None, estimate=timing,
                        approximate_location=profile.approximate_location, city=profile.city,
                        blocked_by=blocked)

    def empty(self) -> None:
        if self.cart.id:
            self.db.execute(delete(CartItem).where(CartItem.cart_id == self.cart.id))
        self.quantities.clear()
        self.cart.restaurant_id = None
        self.cart.version += 1
        self.cart.limits = {}
        self.rules = Limits()

    def save(self, view: CartView) -> None:
        if self.cart.id:
            self.db.execute(delete(CartItem).where(CartItem.cart_id == self.cart.id))
        self.cart.restaurant_id = view.restaurant_id
        self.cart.limits = self.rules.model_dump()
        self.db.add(self.cart)
        self.db.flush()
        self.db.add_all(CartItem(cart_id=self.cart.id, restaurant_id=view.restaurant_id,
                                 dish_id=line.dish_id, quantity=line.quantity)
                        for line in view.items)


def view_cart(db: Session, user: User, speed: int) -> CartResult:
    return CartResult(cart=Basket(db, user, speed).quote(allow_blocked=True))


def add_to_cart(db: Session, user: User, change: Edit, speed: int) -> CartResult:
    basket = Basket(db, user, speed)
    if change.request_id:
        fingerprint = digest(change.model_dump_json())
        previous = db.get(CartRequest, (user.id, change.request_id))
        if previous:
            if previous.payload_digest != fingerprint:
                raise ApiError(409, "EDIT_CONFLICT", "Use a different request ID for a new edit.")
            return CartResult(cart=basket.quote(allow_blocked=True))
    basket.edit(change)
    view = basket.quote(allow_blocked=change.action == "remove")
    invalidate(db, user.id)
    basket.cart.version += 1
    view.version = basket.cart.version
    basket.save(view)
    if change.request_id:
        db.add(CartRequest(user_id=user.id, request_id=change.request_id,
                           payload_digest=fingerprint, resulting_version=view.version))
    db.commit()
    return CartResult(cart=view)


def clear_cart(db: Session, user: User, speed: int) -> CartResult:
    basket = Basket(db, user, speed)
    if basket.quantities:
        invalidate(db, user.id)
        basket.empty()
        db.commit()
    return CartResult(cart=basket.quote())
