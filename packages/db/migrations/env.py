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

# Tables the PostGIS extensions create (postgis, and postgis_topology, which the postgis/postgis image
# installs in POSTGRES_DB and puts on the search_path), not our models. Skipped only when the database has
# them and no model does, so a future model named `layer` or `topology` is still compared.
POSTGIS_TABLES = {"spatial_ref_sys", "layer", "topology"}
# Key of the transaction-level advisory lock that serialises concurrent `alembic upgrade` runs.
MIGRATION_LOCK_ID = 4815162342


def include_object(_obj: object, name: str | None, type_: str, reflected: bool, compare_to: object) -> bool:
    return not (type_ == "table" and reflected and compare_to is None and name in POSTGIS_TABLES)


def run_migrations_offline() -> None:
    context.configure(
        url=get_database_settings().url(),
        target_metadata=target_metadata,
        literal_binds=True,
        include_object=include_object,
    )
    with context.begin_transaction():
        context.run_migrations()


def _run(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata, include_object=include_object)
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
