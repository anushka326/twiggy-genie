"""Read account history. Only explicit settings and a forget boundary are stored."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, StrictBool, field_validator, model_validator
from sqlalchemy import func, select

from app.agent.policy import CUISINES, safe_name
from app.models.commerce import Order, OrderItem
from app.models.foundation import Dish, FoodMemory, Restaurant, User
from app.schemas.accounts import Input

Spice = Literal["mild", "medium", "spicy"]


class EditMemory(Input):
    enabled: StrictBool | None = None
    cuisine: str | None = None
    spice: Spice | None = None

    @field_validator("cuisine")
    @classmethod
    def known(cls, value):
        if value is not None and value not in CUISINES:
            raise ValueError("Choose a catalogue cuisine")
        return value

    @model_validator(mode="after")
    def valid(self):
        if not self.model_fields_set or "enabled" in self.model_fields_set and self.enabled is None:
            raise ValueError("Supply a valid preference change")
        return self


class Habit(BaseModel):
    dish_id: str
    name: str
    cuisine: str
    count: int
    quantity: int
    latest: datetime
    last_order: bool
    matches: int


class Memory(BaseModel):
    enabled: bool = True
    cuisine: str | None = None
    spice: Spice | None = None
    updated_at: datetime | None = None
    inferred: list[Habit] = Field(default_factory=list)


def update(db, uid, edit: EditMemory | None):
    # Serialize concurrent first saves and resets using the existing owner row.
    db.execute(select(User.id).where(User.id == uid).with_for_update())
    record = db.get(FoodMemory, uid, populate_existing=True)
    if record is None:
        record = FoodMemory(user_id=uid, enabled=True)
        db.add(record)
    now = db.scalar(select(func.clock_timestamp()))
    if edit is None:
        record.cuisine = record.spice = None
        record.learn_after = now
    else:
        if edit.enabled is not None and edit.enabled != record.enabled:
            record.learn_after = now
        for key, value in edit.model_dump(exclude_unset=True).items():
            setattr(record, key, value)
    record.updated_at = now
    db.flush()


def snapshot(db, uid):
    saved = db.get(FoodMemory, uid)
    data = Memory()
    if saved:
        data = Memory(enabled=saved.enabled, cuisine=saved.cuisine, spice=saved.spice,
                      updated_at=saved.updated_at)
    if not data.enabled:
        return data
    newest = (Order.placed_at.desc(), Order.id.desc())
    history = select(
        OrderItem.dish_id, OrderItem.quantity, Order.placed_at,
        func.count().over(partition_by=OrderItem.dish_id).label("frequency"),
        func.row_number().over(partition_by=OrderItem.dish_id, order_by=newest).label("line_number"),
        func.dense_rank().over(order_by=newest).label("order_number"),
    ).join(Order, OrderItem.order_id == Order.id).where(
        Order.user_id == uid, Order.status != "CANCELLED")
    if saved and saved.learn_after:
        history = history.where(Order.placed_at > saved.learn_after)
    lines = history.subquery()
    query = (select(lines, Dish.name, Dish.spice_level, Restaurant.cuisine)
             .join(Dish, Dish.id == lines.c.dish_id)
             .join(Restaurant, Restaurant.id == Dish.restaurant_id)
             .where(lines.c.line_number == 1))
    for row in db.execute(query):
        level = "spicy" if row.spice_level >= 3 else "medium" if row.spice_level == 2 else "mild"
        data.inferred.append(Habit(
            dish_id=row.dish_id, name=safe_name(row.name), cuisine=row.cuisine,
            count=row.frequency, quantity=row.quantity, latest=row.placed_at,
            last_order=row.order_number == 1,
            matches=int(data.cuisine == row.cuisine) + int(data.spice == level)))
    data.inferred.sort(key=lambda x: (-x.count, -x.matches, -x.latest.timestamp(), x.dish_id))
    # Retain every last-order line for ambiguity detection even outside the top five.
    data.inferred = [x for i, x in enumerate(data.inferred) if i < 5 or x.last_order]
    return data
