"""Restart-safe simulation. Advance under a row lock at reads and cancellation."""
from collections import defaultdict
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import ApiError
from app.models.commerce import Order, OrderEvent, OrderItem
from app.models.foundation import User
from app.schemas.commerce import Event, History, Line, OrderResult, OrderView

Clock = Callable[[], datetime]
FORWARD = ("PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED")
CANCELLABLE = {"PLACED", "ACCEPTED"}


def now_utc(db: Session, clock: Clock | None = None) -> datetime:
    # clock_timestamp sees time after a lock wait, unlike transaction start time.
    value = clock() if clock else db.scalar(select(func.clock_timestamp()))
    return value.astimezone(UTC)


def advance(order: Order, now: datetime, config: Settings) -> list[OrderEvent]:
    if order.status == "CANCELLED":
        return []
    events = []
    for index in range(FORWARD.index(order.status) + 1, len(FORWARD)):
        due = order.placed_at + timedelta(seconds=config.simulator_seconds[index - 1])
        if due > now:
            break
        order.status = FORWARD[index]
        order.updated_at = max(order.updated_at, due)
        events.append(OrderEvent(order_id=order.id, status=order.status, occurred_at=order.updated_at))
    return events


def receipt(order: Order, lines: list[Line], events: list[OrderEvent]) -> OrderView:
    return OrderView(order_id=order.id, restaurant_id=order.restaurant_id, items=lines,
                     total=order.total, status=order.status, placed_at=order.placed_at,
                     updated_at=order.updated_at, eta_minutes=order.eta_minutes,
                     can_cancel=order.status in CANCELLABLE,
                     events=[Event.model_validate(event) for event in events])


def _read(db: Session, user: User, config: Settings, *, order_id: UUID | None = None,
          cancel: bool = False, limit: int = 20, offset: int = 0,
          clock: Clock | None = None) -> list[OrderView]:
    query = select(Order).where(Order.user_id == user.id)
    if order_id is not None:
        query = query.where(Order.id == order_id)
    orders = db.scalars(query.order_by(Order.placed_at.desc(), Order.id)
                        .limit(limit).offset(offset).with_for_update()
                        .execution_options(populate_existing=True)).all()
    if not orders:
        if order_id is not None:
            raise ApiError(404, "NOT_FOUND", "Order not found.")
        return []
    now = now_utc(db, clock)
    ids = [order.id for order in orders]
    items = defaultdict(list)
    events = defaultdict(list)
    for item in db.scalars(select(OrderItem).where(OrderItem.order_id.in_(ids))
                           .order_by(OrderItem.dish_id)):
        items[item.order_id].append(Line(
            dish_id=item.dish_id, name=item.name, quantity=item.quantity,
            unit_price=item.unit_price, subtotal=item.unit_price * item.quantity,
            veg_type=item.veg_type, jain_friendly=item.jain_friendly, allergens=item.allergens,
        ))
    for event in db.scalars(select(OrderEvent).where(OrderEvent.order_id.in_(ids))
                            .order_by(OrderEvent.occurred_at, OrderEvent.status)):
        events[event.order_id].append(event)
    views = []
    for order in orders:
        due = advance(order, now, config)
        if cancel and order.status != "CANCELLED":
            if order.status not in CANCELLABLE:
                db.add_all(due)
                db.commit()  # Persist due events even when cancellation is too late.
                raise ApiError(409, "CANNOT_CANCEL", "Preparation or delivery has already started.")
            order.status = "CANCELLED"
            order.updated_at = now
            due.append(OrderEvent(order_id=order.id, status=order.status, occurred_at=now))
        db.add_all(due)
        views.append(receipt(order, items[order.id], events[order.id] + due))
    db.commit()
    return views


def track_order(db: Session, user: User, order_id: UUID, config: Settings,
                clock: Clock | None = None) -> OrderResult:
    return OrderResult(order=_read(db, user, config, order_id=order_id, clock=clock)[0])


def cancel_order(db: Session, user: User, order_id: UUID, config: Settings,
                 clock: Clock | None = None) -> OrderResult:
    return OrderResult(order=_read(db, user, config, order_id=order_id, cancel=True, clock=clock)[0])


def history(db: Session, user: User, config: Settings, limit: int, offset: int,
            clock: Clock | None = None) -> History:
    return History(orders=_read(db, user, config, limit=limit, offset=offset, clock=clock))
