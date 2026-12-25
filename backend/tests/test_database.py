from datetime import time

import pytest
import sqlalchemy as sa
from sqlalchemy.orm import Session

from app.models.foundation import Dish, Restaurant
from scripts import inspect_dataset
from scripts import seed_database
from tests.conftest import fresh_schema

pytestmark = pytest.mark.postgres


def test_migrated_schema_and_repeat_seed(db, seeded, records):
    _, first = seeded
    name = db.get_execution_options()["schema_translate_map"]["twiggy"]
    assert name.startswith("twiggy_test_")
    assert set(sa.inspect(db).get_table_names(schema=name)) == {
        "alembic_version", "users", "profiles", "restaurants", "dishes", "carts",
        "cart_items", "cart_requests", "confirmations", "orders", "order_items", "order_events",
        "conversations", "agent_runs", "food_memory"}
    assert db.scalar(sa.text("SELECT 1")) == 1
    repeat = seed_database.seed(db, records)
    for key, size in (("restaurants", 120), ("dishes", 3000)):
        assert first[key] == dict(inserted=size, skipped=0, updated=0, invalid=0, verified_total=size)
        assert repeat[key] == dict(inserted=0, skipped=size, updated=0, invalid=0, verified_total=size)


def test_ids_foreign_keys_and_values(db, records):
    with Session(db, join_transaction_mode="create_savepoint") as session:
        assert set(session.scalars(sa.select(Restaurant.id))) == {r["id"] for r in records[0]}
        assert set(session.scalars(sa.select(Dish.id))) == {d["id"] for d in records[1]}
        assert session.scalar(sa.select(sa.func.count()).select_from(Dish).join(Restaurant)) == 3000
        assert session.get(Dish, "D0013").spice_level == 0
        assert session.scalar(sa.select(sa.func.count()).select_from(Dish).where(Dish.spice_level == 0)) == 430
        assert session.get(Restaurant, "R013").is_open is False
        overnight = session.scalar(sa.select(Restaurant).where(Restaurant.open_hours == "18:00-02:00"))
        assert overnight.scheduled_at(time(23)) and overnight.scheduled_at(time(1))
        assert not overnight.scheduled_at(time(2)) and not overnight.scheduled_at(time(12))
        ids = dict(inspect_dataset.description_outliers(records[0]))
        descriptions = dict(session.execute(sa.select(Restaurant.id, Restaurant.description)
                                            .where(Restaurant.id.in_(ids))).all())
        assert len(descriptions) == 8
        assert descriptions == {r["id"]: r["description"] for r in records[0] if r["id"] in ids}


def test_failed_seed_rolls_back_and_fk_enforced(db, records, monkeypatch):
    # Use only the original rows. A dish cannot be loaded without its parent.
    with fresh_schema(db):
        with pytest.raises(sa.exc.IntegrityError), db.begin_nested():
            db.execute(sa.insert(Dish.__table__), records[1][0])
        original = seed_database.compare_database

        def stop_before_dishes(conn, table, rows):
            if table.name == "dishes":
                raise seed_database.SeedError("simulated interruption")
            return original(conn, table, rows)

        monkeypatch.setattr(seed_database, "compare_database", stop_before_dishes)
        with pytest.raises(seed_database.SeedError):
            seed_database.seed(db, records)
        assert db.scalar(sa.select(sa.func.count()).select_from(Restaurant)) == 0
