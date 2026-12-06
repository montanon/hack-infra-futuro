"""The titular's answers to an ICSARA, written on the platform (HIF-213).

An answer belongs to a case, not to the expediente: a simulation answers its project's real ICSARA
observations, and two simulations of one project keep their own answers. One row per case and observation,
replaced when the titular edits it and deleted when they clear it. ``answered_by`` is the signed-in
caller's opaque subject (never a name or an e-mail), as ``case_event.triggered_by`` stores it.
"""

from sqlalchemy import Text, UniqueConstraint
from sqlmodel import Field

from hif_db.models._base import Timestamped, fk_field, id_field


class IcsaraAnswer(Timestamped, table=True):
    """The titular's answer to one ICSARA observation, on one case."""

    __tablename__ = "icsara_answer"
    __table_args__ = (UniqueConstraint("case_id", "observation_id"),)

    id: int = id_field()  # set by the database at flush; never read before
    case_id: int = fk_field("seia_case.id")
    observation_id: int = fk_field("observation.id")
    text: str = Field(sa_type=Text)
    answered_by: str = Field(sa_type=Text)
