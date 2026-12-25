from datetime import datetime, time
from decimal import Decimal
from uuid import UUID, uuid4

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.core.catalogue import Allergen, City, Diet, VegType, sql_values


class Base(DeclarativeBase):
    metadata = sa.MetaData(schema="twiggy")
    type_annotation_map = {str: sa.Text(), datetime: sa.DateTime(timezone=True)}


class Location:
    city: Mapped[str]
    lat: Mapped[Decimal] = mapped_column(sa.Numeric(8, 5))
    lng: Mapped[Decimal] = mapped_column(sa.Numeric(8, 5))


def location_checks():
    return (
        sa.CheckConstraint(f"city IN ({sql_values(City)})", name="city_valid"),
        sa.CheckConstraint("lat BETWEEN -90 AND 90 AND lng BETWEEN -180 AND 180",
                           name="coordinates_valid"),
    )


def allergen_check():
    return sa.CheckConstraint(
        f"allergens <@ ARRAY[{sql_values(Allergen)}]::text[] "
        "AND array_position(allergens, NULL) IS NULL", name="known_allergens",
    )


class Restaurant(Location, Base):
    __tablename__ = "restaurants"
    id: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str]
    cuisine: Mapped[str]
    description: Mapped[str]
    rating: Mapped[Decimal] = mapped_column(sa.Numeric(2, 1))
    open_hours: Mapped[str]
    is_open: Mapped[bool]
    price_band: Mapped[int] = mapped_column(sa.SmallInteger)
    __table_args__ = (
        *location_checks(),
        sa.CheckConstraint("id ~ '^R[0-9]{3}$'", name="restaurant_id_format"),
        sa.CheckConstraint("rating BETWEEN 0 AND 5", name="restaurant_rating"),
        sa.CheckConstraint("price_band BETWEEN 1 AND 4", name="restaurant_price_band"),
        sa.Index("ix_restaurants_search", "city", "is_open", "cuisine", sa.desc("rating")),
    )

    def scheduled_at(self, local_time: time) -> bool:
        """Display-only local hours. Order availability is the supplied is_open flag."""
        start, end = map(time.fromisoformat, self.open_hours.split("-"))
        if start > end:
            return local_time >= start or local_time < end
        return start <= local_time < end


class Dish(Base):
    __tablename__ = "dishes"
    id: Mapped[str] = mapped_column(primary_key=True)
    restaurant_id: Mapped[str] = mapped_column(sa.ForeignKey(Restaurant.id))
    name: Mapped[str]
    veg_type: Mapped[str]
    jain_friendly: Mapped[bool]
    spice_level: Mapped[int] = mapped_column(sa.SmallInteger)
    allergens: Mapped[list[str]] = mapped_column(ARRAY(sa.Text()))
    price: Mapped[int]
    prep_minutes: Mapped[int]
    rating: Mapped[Decimal] = mapped_column(sa.Numeric(2, 1))
    __table_args__ = (
        sa.CheckConstraint("id ~ '^D[0-9]{4}$'", name="dish_id_format"),
        sa.CheckConstraint(f"veg_type IN ({sql_values(VegType)})", name="dish_diet"),
        sa.CheckConstraint("NOT jain_friendly OR veg_type = 'veg'", name="jain_veg"),
        sa.CheckConstraint("spice_level BETWEEN 0 AND 5", name="dish_spice"),
        sa.CheckConstraint("price > 0 AND prep_minutes > 0", name="dish_positive"),
        sa.CheckConstraint("rating BETWEEN 0 AND 5", name="dish_rating"),
        allergen_check(),
        sa.UniqueConstraint("restaurant_id", "id", name="uq_menu_dish"),
        sa.Index("ix_dishes_menu", "restaurant_id", "veg_type", "price"),
    )


class FoodMemory(Base):
    __tablename__ = "food_memory"
    user_id: Mapped[UUID] = mapped_column(sa.ForeignKey("twiggy.users.id", ondelete="CASCADE"), primary_key=True)
    enabled: Mapped[bool] = mapped_column(server_default=sa.true())
    cuisine: Mapped[str | None]
    spice: Mapped[str | None]
    learn_after: Mapped[datetime | None]
    updated_at: Mapped[datetime] = mapped_column(server_default=sa.func.now())
    __table_args__ = (sa.CheckConstraint("spice IN ('mild','medium','spicy')", name="memory_spice"),)


class User(Base):
    __tablename__ = "users"
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    kind: Mapped[str]
    email: Mapped[str | None] = mapped_column(unique=True)
    password_hash: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(server_default=sa.func.now())
    expires_at: Mapped[datetime | None] = mapped_column(index=True)
    __table_args__ = (
        sa.CheckConstraint(
            "(kind = 'member' AND email IS NOT NULL AND email = lower(btrim(email)) "
            "AND password_hash IS NOT NULL AND expires_at IS NULL) OR "
            "(kind = 'eval' AND email IS NULL AND password_hash IS NULL "
            "AND expires_at IS NOT NULL AND expires_at > created_at)", name="account_kind"),
    )


class Profile(Location, Base):
    __tablename__ = "profiles"
    user_id: Mapped[UUID] = mapped_column(sa.ForeignKey(User.id), primary_key=True)
    address: Mapped[str | None]
    approximate_location: Mapped[bool]
    diet: Mapped[str]
    allergens: Mapped[list[str]] = mapped_column(ARRAY(sa.Text()))
    budget: Mapped[int]
    version: Mapped[int] = mapped_column(server_default="1")
    __table_args__ = (
        *location_checks(),
        allergen_check(),
        sa.CheckConstraint(f"diet IN ({sql_values(Diet)})", name="profile_diet"),
        sa.CheckConstraint("budget > 0 AND version > 0", name="profile_positive"),
        sa.CheckConstraint("approximate_location OR (address IS NOT NULL AND btrim(address) <> '')",
                           name="profile_address"),
    )
