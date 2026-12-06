"""The queue of on-demand expediente fetches (HIF-228, ADR-0035).

The API enqueues one row per e-SEIA expediente; a separate browser worker claims it, reads the
expediente's document index and reports progress here. The queue is this table: one row per ``seia_id``.
"""

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Integer, Text, UniqueConstraint, func
from sqlmodel import Field, SQLModel

from hif_db.models._base import id_field, one_of

FETCH_STATUSES = ("pending", "running", "done", "failed", "blocked")


class ExpedienteFetch(SQLModel, table=True):
    __tablename__ = "expediente_fetch"
    __table_args__ = (UniqueConstraint("seia_id"), one_of("status", FETCH_STATUSES, "status"))

    id: int = id_field()  # set by the database at flush; never read before
    seia_id: int = Field(sa_type=BigInteger)
    status: str = Field(default="pending", sa_type=Text, sa_column_kwargs={"server_default": "pending"})
    documents_total: int | None = Field(default=None, sa_type=Integer)
    documents_done: int = Field(default=0, sa_type=Integer, sa_column_kwargs={"server_default": "0"})
    error: str | None = Field(default=None, sa_type=Text)
    requested_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),
        sa_column_kwargs={"server_default": func.now(), "nullable": False},
    )
    started_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    finished_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))


# The source_ref of the container proceeding the on-demand fetcher files an e-SEIA document
# index under (ADR-0035). The ficha lists its documents, not the container itself.
INDEX_PROCEEDING_REF = "evaluacion-index"
