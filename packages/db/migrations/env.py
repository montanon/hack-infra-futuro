"""Alembic environment: the URL and metadata come from ``hif_db``, so there is one source of truth."""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, func, pool, select
from sqlalchemy.engine import Connection

from hif_db.models import Base
from hif_db.settings import get_database_settings

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata

POSTGIS_TABLES = {"spatial_ref_sys"}  # created by the postgis extension, not by our models
# Key of the transaction-level advisory lock that serialises concurrent `alembic upgrade` runs.
MIGRATION_LOCK_ID = 4815162342


def include_name(name: str | None, type_: str, _parent_names: object) -> bool:
    return not (type_ == "table" and name in POSTGIS_TABLES)


def run_migrations_offline() -> None:
    context.configure(
        url=get_database_settings().url(),
        target_metadata=target_metadata,
        literal_binds=True,
        include_name=include_name,
    )
    with context.begin_transaction():
        context.run_migrations()


def _run(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata, include_name=include_name)
    with context.begin_transaction():
        # Both APIs migrate at start-up: the second waits here, then finds head already applied.
        connection.execute(select(func.pg_advisory_xact_lock(MIGRATION_LOCK_ID)))
        context.run_migrations()


def run_migrations_online() -> None:
    connection = config.attributes.get("connection")  # tests pass one (Alembic cookbook)
    if connection is not None:
        _run(connection)
        return
    engine = create_engine(get_database_settings().url(), poolclass=pool.NullPool)
    with engine.connect() as conn:
        _run(conn)


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
