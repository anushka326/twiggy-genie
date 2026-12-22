"""Seed the official v1 files from the repository root. Never update or delete a row."""
import json
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import Connection, insert, select

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from scripts import inspect_dataset as source
from app.core.catalogue import Allergen, City, VegType
from app.core.config import load_settings
from app.core.database import build_engine
from app.models.foundation import Dish, Restaurant


class Record(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", allow_inf_nan=False)
    name: str = Field(min_length=1)
    rating: float = Field(ge=0, le=5)


class RestaurantRow(Record):
    id: str = Field(pattern=r"^R[0-9]{3}$")
    city: City
    cuisine: str = Field(min_length=1)
    description: str
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    open_hours: str = Field(pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]-([01][0-9]|2[0-3]):[0-5][0-9]$")
    is_open: bool
    price_band: int = Field(ge=1, le=4)


class DishRow(Record):
    id: str = Field(pattern=r"^D[0-9]{4}$")
    restaurant_id: str
    veg_type: VegType
    jain_friendly: bool
    spice_level: int = Field(ge=0, le=5)
    allergens: list[Allergen]
    price: int = Field(gt=0)
    prep_minutes: int = Field(gt=0)


class SeedError(Exception):
    def __init__(self, reason: str, invalid: int = 0):
        self.invalid = invalid
        super().__init__(reason)


def load_records():
    if not all((source.RAW / filename).is_file() for filename in source.FILES):
        raise SeedError("Missing official inputs. Run the dataset inspector first.")
    source.prepare(False)
    restaurants = source.load_json("restaurants")
    dishes = source.load_json("dishes")
    expected = {f"R{i:03d}" for i in range(1, 121)}
    for rows, model, ids, name in (
        (restaurants, RestaurantRow, expected, "restaurants"),
        (dishes, DishRow, {f"D{i:04d}" for i in range(1, 3001)}, "dishes"),
    ):
        seen = set()
        invalid = 0
        for row in rows:
            try:
                parsed = model.model_validate(row)
            except ValidationError:
                invalid += 1
                continue
            if parsed.id in seen or parsed.id not in ids:
                invalid += 1
            seen.add(parsed.id)
        if invalid or seen != ids:
            raise SeedError(f"Invalid or missing {name} records", invalid)
        comparison = source.compare(rows, source.load_csv(name))
        if not comparison["equal"]:
            raise SeedError(f"CSV mismatch in {name}", max(comparison["json_only"], comparison["csv_only"]))
    counts = Counter(d["restaurant_id"] for d in dishes)
    if counts != {key: 25 for key in expected}:
        raise SeedError("Unexpected menu sizes or references",
                        sum(n for key, n in counts.items() if key not in expected))
    return restaurants, dishes


def compare_database(conn: Connection, table, records):
    expected = {r["id"]: r for r in records}
    existing = set()
    conflicts = 0
    for row in conn.execute(select(table)).mappings():
        key = row["id"]
        existing.add(key)
        original = expected.get(key)
        if original is None or any(
            row[name] != (Decimal(str(value)) if isinstance(value, float) else value)
            for name, value in original.items()
        ):
            conflicts += 1
    if conflicts:
        raise SeedError(f"Unexpected or changed {table.name} rows. Nothing overwritten.", conflicts)
    return [row for row in records if row["id"] not in existing]


def seed(conn: Connection, records) -> dict:
    """Caller owns the transaction. A savepoint protects an existing transaction too."""
    tables = [(Restaurant.__table__, records[0]), (Dish.__table__, records[1])]
    stats = {}
    with conn.begin_nested():
        for table, rows in tables:
            missing = compare_database(conn, table, rows)
            for start in range(0, len(missing), 400):
                conn.execute(insert(table).values(missing[start:start + 400]))
            stats[table.name] = dict(inserted=len(missing), skipped=len(rows) - len(missing),
                                     updated=0, invalid=0)
        for table, rows in tables:
            if compare_database(conn, table, rows):
                raise SeedError(f"Final {table.name} verification failed")
            stats[table.name]["verified_total"] = len(rows)
    return stats


def main() -> int:
    try:
        records = load_records()
        engine = build_engine(load_settings().database_url)
        try:
            with engine.begin() as connection:
                report = seed(connection, records)
        finally:
            engine.dispose()
    except Exception as exc:
        # Do not print SQL parameters, connection details or raw catalogue values.
        reason = str(exc) if isinstance(exc, SeedError) else type(exc).__name__
        print(json.dumps(dict(committed=False, error=reason, inserted=0, updated=0,
                              skipped=0, invalid=getattr(exc, "invalid", None))))
        return 1
    print(json.dumps(dict(committed=True, **report), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
