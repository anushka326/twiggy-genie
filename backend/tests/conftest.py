import asyncio
from contextlib import contextmanager
from uuid import uuid4

import httpx
import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config

from app.application import create_app
from app.core.config import ROOT, load_settings
from app.core.database import build_engine
from scripts.seed_database import load_records, seed


@contextmanager
def fresh_schema(connection):
    """A second schema can reuse the same connection inside a test savepoint."""
    name = "twiggy_test_" + uuid4().hex
    previous = connection.get_execution_options().get("schema_translate_map")
    config = Config(str(ROOT / "backend" / "alembic.ini"))
    config.attributes.update(connection=connection, schema=name)
    command.upgrade(config, "head")
    connection.execution_options(schema_translate_map={"twiggy": name})
    try:
        assert sa.inspect(connection).has_table("users", schema=name)
        yield connection
    finally:
        connection.execution_options(schema_translate_map=previous)


@contextmanager
def temporary_schema(settings):
    """Own one outer transaction. No commit, drop, or tests on the application schema."""
    if settings.app_env == "production" and not settings.test_database_url:
        raise RuntimeError("A separate TEST_DATABASE_URL is required in production.")
    engine = build_engine(settings.test_database_url or settings.database_url)
    try:
        try:
            connection = engine.connect()
        except sa.exc.OperationalError as exc:
            raise RuntimeError(f"Test database connection failed ({type(exc.orig).__name__})") from None
        with connection:
            outer = connection.begin()
            try:
                with fresh_schema(connection):
                    yield connection
            finally:
                if not outer.is_active:
                    raise RuntimeError("Outer test transaction was ended unexpectedly.")
                outer.rollback()
    finally:
        engine.dispose()


@pytest.fixture(scope="session")
def settings():
    return load_settings()


@pytest.fixture(scope="session")
def records():
    return load_records()


@pytest.fixture(scope="module")
def seeded(settings, records):
    # Bound the lifetime of the open rollback transaction on remote PostgreSQL.
    # A lost connection in one module cannot poison the following modules.
    with temporary_schema(settings) as db:
        report = seed(db, records)
        yield db, report


@pytest.fixture
def db(seeded):
    connection, _ = seeded
    savepoint = connection.begin_nested()
    try:
        yield connection
    finally:
        savepoint.rollback()


class ApiClient:
    """Run real ASGI requests sequentially on the test transaction."""
    def __init__(self, app):
        self.app = app

    def request(self, method, path, *, token=None, **kwargs):
        async def send():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app),
                                         base_url="http://localhost") as client:
                if token is not None:
                    kwargs["headers"] = {"Authorization": "Bearer " + token}
                return await client.request(method, path, **kwargs)
        return asyncio.run(send())


@pytest.fixture
def api(db, settings):
    return ApiClient(create_app(settings, db))
