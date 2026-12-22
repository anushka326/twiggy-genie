"""Preview, challenge and atomically consume a single user-bound approval."""
import secrets
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import ApiError
from app.guardrails.commerce import EXTRA_APPROVAL_ABOVE, tighten
from app.models.commerce import ACTIVE, Confirmation, Order, OrderEvent, OrderItem
from app.models.foundation import User
from app.schemas.commerce import (
    CartView, Challenge, Placement, Placed, Preview, PreviewInput, RestaurantView,
)
from app.services.cart import Basket, digest, invalidate
from app.services.orders import Clock, now_utc, receipt


def _snapshot(basket: Basket, view: CartView) -> dict:
    profile = basket.profile
    return {
        "cart": view.model_dump(mode="json"),
        "restaurant": RestaurantView.model_validate(basket.restaurant).model_dump(mode="json"),
        "destination": {"address": profile.address, "city": profile.city,
                        "lat": str(profile.lat), "lng": str(profile.lng),
                        "approximate": profile.approximate_location},
    }


def preview_order(db: Session, user: User, data: PreviewInput, config: Settings,
                  clock: Clock | None = None) -> Preview:
    basket = Basket(db, user, config.travel_speed_kmh)
    if not basket.quantities:
        raise ApiError(409, "EMPTY_CART", "Add a dish before requesting a preview.")
    basket.rules = tighten(basket.rules, data.limits)
    view = basket.quote()
    invalidate(db, user.id)
    basket.cart.limits = basket.rules.model_dump()
    token = secrets.token_urlsafe(32)
    expires = now_utc(db, clock) + timedelta(seconds=config.confirmation_ttl_seconds)
    db.add(Confirmation(
        user_id=user.id, cart_id=basket.cart.id, cart_version=view.version,
        profile_version=basket.profile.version, total=view.total, stage="pending",
        token_digest=digest(token), expires_at=expires, snapshot=_snapshot(basket, view),
    ))
    location = "Estimated city centre" if view.approximate_location else "Saved delivery address"
    preview = Preview(cart=view, restaurant=RestaurantView.model_validate(basket.restaurant),
                      destination_summary=f"{location}, {view.city}", confirmation_id=token,
                      expires_at=expires, requires_additional_confirmation=view.total > EXTRA_APPROVAL_ABOVE)
    db.commit()
    return preview


def _invalid() -> ApiError:
    return ApiError(409, "INVALID_CONFIRMATION", "Request a fresh preview and approve it.")


def place_order(db: Session, user: User, data: Placement, config: Settings,
                clock: Clock | None = None) -> Placed | Challenge:
    basket = Basket(db, user, config.travel_speed_kmh)
    approval = db.scalar(select(Confirmation).where(
        Confirmation.user_id == user.id,
        Confirmation.token_digest == digest(data.confirmation_id),
    ).with_for_update().execution_options(populate_existing=True))
    if not approval or approval.stage not in ACTIVE or data.approval != "yes":
        raise _invalid()
    if (not basket.quantities or approval.cart_id != basket.cart.id
            or approval.cart_version != basket.cart.version
            or approval.profile_version != basket.profile.version):
        raise ApiError(409, "PREVIEW_CHANGED", "Cart or profile changed. Preview again.")
    view = basket.quote()
    snapshot = _snapshot(basket, view)
    if approval.total != view.total or approval.snapshot != snapshot:
        raise ApiError(409, "PREVIEW_CHANGED", "Order details changed. Preview again.")
    now = now_utc(db, clock)
    if now >= approval.expires_at:
        raise ApiError(409, "PREVIEW_EXPIRED", "This preview expired. Preview again.")

    second = data.additional_confirmation_id
    if approval.stage == "pending":
        if second is not None:
            raise _invalid()
        if view.total > EXTRA_APPROVAL_ABOVE:
            challenge = secrets.token_urlsafe(32)
            approval.challenge_digest = digest(challenge)
            approval.stage = "challenge"
            response = Challenge(total=view.total, additional_confirmation_id=challenge,
                                 expires_at=approval.expires_at)
            db.commit()
            return response
    elif not second or not secrets.compare_digest(approval.challenge_digest, digest(second)):
        raise _invalid()

    order = Order(user_id=user.id, confirmation_id=approval.id,
                  restaurant_id=view.restaurant_id, address_snapshot=snapshot["destination"],
                  total=view.total, eta_minutes=view.eta_minutes, status="PLACED",
                  placed_at=now, updated_at=now)
    db.add(order)
    db.flush()
    db.add_all(OrderItem(order_id=order.id, **line.model_dump(exclude={"subtotal"}))
               for line in view.items)
    event = OrderEvent(order_id=order.id, status="PLACED", occurred_at=now)
    db.add(event)
    approval.stage = "consumed"
    approval.challenge_digest = None
    approval.consumed_at = now
    basket.empty()
    result = Placed(order=receipt(order, view.items, [event]), order_id=order.id)
    db.commit()
    return result
