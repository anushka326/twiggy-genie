"""Migrate only the private application schema. Never interpolate connection strings into ini."""
from alembic import context
from sqlalchemy import Connection
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.schema import CreateSchema

from app.core.config import load_settings
from app.core.database import build_engine
from app.models.foundation import Base
from app.models import chat, commerce  # Register all mapped tables for Alembic comparisons.

config = context.config
schema = config.attributes.get("schema", "twiggy")


def run(connection: Connection) -> None:
    connection.execute(CreateSchema(schema, if_not_exists=True))
    context.configure(
        connection=connection, target_metadata=Base.metadata,
        version_table_schema=schema, include_schemas=True,
        include_name=lambda name, type_, parents: type_ != "schema" or name == schema,
    )
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    context.configure(url="postgresql+psycopg://", literal_binds=True,
                      version_table_schema=schema, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.execute(CreateSchema(schema, if_not_exists=True))
        context.run_migrations()
elif "connection" in config.attributes:
    run(config.attributes["connection"])
else:
    engine = build_engine(load_settings().database_url)
    try:
        with engine.begin() as connection:
            run(connection)
    except SQLAlchemyError as exc:
        raise RuntimeError(f"Migration failed ({type(exc).__name__}). Check access and schema.") from None
    finally:
        engine.dispose()
