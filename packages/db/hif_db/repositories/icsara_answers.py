"""The titular's ICSARA answers on a case (HIF-213). Repositories only flush: the caller's transaction commits."""

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import IcsaraAnswer, Observation


class IcsaraAnswers:
    def __init__(self, session: Session) -> None:
        self.session = session

    def for_icsara(self, case_id: int, icsara_id: int) -> list[IcsaraAnswer]:
        """The case's answers to the ICSARA's observations, in the observations' order."""
        return list(
            self.session.scalars(
                select(IcsaraAnswer)
                .join(Observation, col(Observation.id) == col(IcsaraAnswer.observation_id))
                .where(col(IcsaraAnswer.case_id) == case_id, col(Observation.icsara_id) == icsara_id)
                .order_by(col(Observation.id))
            )
        )

    def save(self, case_id: int, observation_id: int, *, text: str, answered_by: str) -> IcsaraAnswer:
        """Insert the answer, or replace the one the case already has for the observation."""
        stmt = insert(IcsaraAnswer).values(
            case_id=case_id, observation_id=observation_id, text=text, answered_by=answered_by
        )
        stmt = stmt.on_conflict_do_update(
            index_elements=["case_id", "observation_id"],
            set_={"text": stmt.excluded.text, "answered_by": stmt.excluded.answered_by, "updated_at": func.now()},
        ).returning(IcsaraAnswer)
        answer = self.session.scalars(stmt, execution_options={"populate_existing": True}).one()
        self.session.flush()
        return answer

    def clear(self, case_id: int, observation_id: int) -> None:
        self.session.execute(
            delete(IcsaraAnswer).where(
                col(IcsaraAnswer.case_id) == case_id, col(IcsaraAnswer.observation_id) == observation_id
            )
        )
        self.session.flush()
