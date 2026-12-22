"""Private PostgreSQL tables for one active cart and immutable order receipts."""
from datetime import datetime
from uuid import UUID, uuid4

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.foundation import Base, Dish, Restaurant, User

ACTIVE = ("pending", "challenge")
STATES = ("PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED", "CANCELLED")


class Cart(Base):
    __tablename__ = "carts"
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(sa.ForeignKey(User.id), unique=True)
    restaurant_id: Mapped[str | None] = mapped_column(sa.ForeignKey(Restaurant.id))
    version: Mapped[int] = mapped_column(default=0)
    limits: Mapped[dict] = mapped_column(JSONB, default=dict)
    updated_at: Mapped[datetime] = mapped_column(server_default=sa.func.now(), onupdate=sa.func.now())
    __table_args__ = (
        sa.UniqueConstraint("id", "user_id", name="uq_cart_owner"),
        sa.UniqueConstraint("id", "restaurant_id", name="uq_cart_restaurant"),
        sa.CheckConstraint("version >= 0", name="cart_version"),
    )


class CartItem(Base):
    __tablename__ = "cart_items"
    cart_id: Mapped[UUID] = mapped_column(primary_key=True)
    dish_id: Mapped[str] = mapped_column(primary_key=True)
    restaurant_id: Mapped[str]
    quantity: Mapped[int]
    __table_args__ = (
        sa.ForeignKeyConstraint(["cart_id", "restaurant_id"], [Cart.id, Cart.restaurant_id]),
        sa.ForeignKeyConstraint(["restaurant_id", "dish_id"], [Dish.restaurant_id, Dish.id]),
        sa.CheckConstraint("quantity BETWEEN 1 AND 99", name="cart_quantity"),
    )


class CartRequest(Base):
    __tablename__ = "cart_requests"
    user_id: Mapped[UUID] = mapped_column(sa.ForeignKey(User.id), primary_key=True)
    request_id: Mapped[UUID] = mapped_column(primary_key=True)
    payload_digest: Mapped[str]
    resulting_version: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(server_default=sa.func.now())


class Confirmation(Base):
    __tablename__ = "confirmations"
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID]
    cart_id: Mapped[UUID]
    cart_version: Mapped[int]
    profile_version: Mapped[int]
    snapshot: Mapped[dict] = mapped_column(JSONB)
    total: Mapped[int]
    token_digest: Mapped[str] = mapped_column(unique=True)
    challenge_digest: Mapped[str | None]
    stage: Mapped[str]
    expires_at: Mapped[datetime] = mapped_column(index=True)
    consumed_at: Mapped[datetime | None]
    __table_args__ = (
        sa.ForeignKeyConstraint(["cart_id", "user_id"], [Cart.id, Cart.user_id]),
        sa.UniqueConstraint("id", "user_id", name="uq_confirmation_owner"),
        sa.CheckConstraint("total > 0 AND cart_version > 0 AND profile_version > 0",
                           name="valid_confirmation"),
        sa.CheckConstraint("stage IN ('pending','challenge','consumed','invalidated')",
                           name="confirmation_stage"),
        sa.CheckConstraint("(stage = 'consumed') = (consumed_at IS NOT NULL)",
                           name="consumption_recorded"),
        sa.CheckConstraint("(stage = 'challenge') = (challenge_digest IS NOT NULL)",
                           name="challenge_bound"),
        sa.Index("uq_cart_live_preview", "cart_id", unique=True,
                 postgresql_where=sa.text("stage IN ('pending', 'challenge')")),
    )


class Order(Base):
    __tablename__ = "orders"
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(sa.ForeignKey(User.id))
    confirmation_id: Mapped[UUID] = mapped_column(unique=True)
    restaurant_id: Mapped[str] = mapped_column(sa.ForeignKey(Restaurant.id))
    address_snapshot: Mapped[dict] = mapped_column(JSONB)
    total: Mapped[int]
    eta_minutes: Mapped[int]
    status: Mapped[str]
    placed_at: Mapped[datetime]
    updated_at: Mapped[datetime]
    __table_args__ = (
        sa.ForeignKeyConstraint(["confirmation_id", "user_id"],
                                [Confirmation.id, Confirmation.user_id]),
        sa.CheckConstraint("total > 0 AND eta_minutes >= 0", name="order_amount"),
        sa.CheckConstraint(f"status IN {STATES}", name="order_status"),
        sa.Index("ix_orders_owner_time", "user_id", sa.desc("placed_at")),
        sa.Index("ix_orders_progress", "status", "placed_at"),
    )


class OrderItem(Base):
    __tablename__ = "order_items"
    order_id: Mapped[UUID] = mapped_column(sa.ForeignKey(Order.id), primary_key=True)
    dish_id: Mapped[str] = mapped_column(sa.ForeignKey(Dish.id), primary_key=True)
    name: Mapped[str]
    quantity: Mapped[int]
    unit_price: Mapped[int]
    veg_type: Mapped[str]
    jain_friendly: Mapped[bool]
    allergens: Mapped[list[str]] = mapped_column(ARRAY(sa.Text()))
    __table_args__ = (
        sa.CheckConstraint("quantity BETWEEN 1 AND 99 AND unit_price > 0", name="order_line_amount"),
    )


class OrderEvent(Base):
    __tablename__ = "order_events"
    order_id: Mapped[UUID] = mapped_column(sa.ForeignKey(Order.id), primary_key=True)
    status: Mapped[str] = mapped_column(primary_key=True)
    occurred_at: Mapped[datetime]
    __table_args__ = (
        sa.CheckConstraint(f"status IN {STATES}", name="event_status"),
        sa.Index("ix_events_order_time", "order_id", "occurred_at"),
    )
