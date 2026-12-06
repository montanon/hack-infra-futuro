"""Every foreign key the S5 and S7 tables declare exists in the database, restricts deletes, and an
orphan row is refused (review lens: no FK went untested)."""

import pytest
from sqlalchemy import ForeignKeyConstraint, insert, inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlmodel import SQLModel

import hif_db.models  # noqa: F401  # registers every table on SQLModel.metadata

TABLES = (
    "icsara",
    "observation",
    "pronouncement",
    "observation_attribution",
    "adenda",
    "pas_grantor",
    "expediente_permit",
    "pronouncement_pas",
    "participation_process",
    "citizen_observation",
    "qualification",
    "rca_commitment",
    "proceeding",
    "proceeding_document",
)
# foreign_key_constraints is a set: sort it or pytest-xdist workers collect these params in
# different orders (PYTHONHASHSEED differs per worker) and the run aborts on collection mismatch.
FKS: list[tuple[str, ForeignKeyConstraint]] = sorted(
    ((name, fk) for name in TABLES for fk in SQLModel.metadata.tables[name].foreign_key_constraints),
    key=lambda pair: (pair[0], tuple(pair[1].column_keys)),
)


@pytest.mark.parametrize(("table", "fk"), FKS, ids=[f"{t}.{'+'.join(fk.column_keys)}" for t, fk in FKS])
def test_each_declared_foreign_key_is_in_the_database_and_restricts(
    session: Session, table: str, fk: ForeignKeyConstraint
) -> None:
    found = {tuple(f["constrained_columns"]): f for f in inspect(session.connection()).get_foreign_keys(table)}
    columns = tuple(fk.column_keys)
    assert columns in found, f"{table}{columns} has no foreign key in the database"
    assert found[columns]["options"].get("ondelete", "RESTRICT").upper() == "RESTRICT"


def test_a_proceeding_lists_a_document_once() -> None:
    """The pair is the primary key: the same document twice in one proceeding is refused."""
    table = SQLModel.metadata.tables["proceeding_document"]
    assert [c.name for c in table.primary_key.columns] == ["proceeding_id", "document_id"]


@pytest.mark.parametrize(
    ("table", "values"),
    [
        ("observation", {"icsara_id": 10**12, "obs_key": "R1-C1-001"}),
        ("participation_process", {"expediente_id": 10**12, "kind": "pac"}),
    ],
)
def test_an_orphan_row_is_refused(session: Session, table: str, values: dict[str, object]) -> None:
    savepoint = session.begin_nested()
    with pytest.raises(IntegrityError):
        session.execute(insert(SQLModel.metadata.tables[table]).values(values))
    savepoint.rollback()
