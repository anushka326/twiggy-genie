from collections.abc import Iterator

from fastapi import Request
from pydantic import SecretStr
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.core.config import postgres_url


def build_engine(url: SecretStr) -> Engine:
    return create_engine(
        postgres_url(url), pool_pre_ping=True, pool_size=4, max_overflow=2,
        pool_timeout=10, hide_parameters=True,
        connect_args={"connect_timeout": 20, "prepare_threshold": None},
    )


def get_session(request: Request) -> Iterator[Session]:
    with Session(request.app.state.engine, expire_on_commit=False,
                 join_transaction_mode="create_savepoint") as session:
        yield session
