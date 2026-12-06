"""The titular's answers to a case's ICSARA, saved on the server so the evaluador reads them (HIF-213).

Which ICSARAs a case has is ``icsara.for_case``'s answer, so a simulation answers its project's real
round. A real expediente's replay is read-only. Blank text clears the answer.
"""

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy.orm import Session

from hif_db.repositories.icsara_answers import IcsaraAnswers
from hif_db.repositories.icsara_reads import IcsaraWithObservations
from platform_api.services import cases, icsara
from platform_api.services import seia_fsm_gen as fsm

MAX_ANSWER = 20_000  # characters; an Adenda answer is a few paragraphs, its annexes go in the PDF
READ_ONLY_MODE = "replay"


class IcsaraNotOnCaseError(LookupError):
    """The ICSARA, or the observation within it, is not one the case answers."""


class CaseReadOnlyError(Exception):
    """A real expediente's replay: nobody answers on it."""


ANSWERING = frozenset({fsm.State.AWAITING_ADENDA})
"""The states the titular answers in: an ICSARA (or a complementario, the same state) awaits the Adenda."""


class AnswersClosedError(Exception):
    """The case does not await an Adenda (no ICSARA yet, the Adenda filed, or past it): answers are history."""


@dataclass(frozen=True, slots=True)
class Answer:
    observation_id: int
    text: str
    updated_at: datetime


def _round(session: Session, case_id: int, icsara_id: int) -> IcsaraWithObservations:
    for found in icsara.for_case(session, case_id):  # raises cases.CaseNotFoundError
        if found.icsara.id == icsara_id:
            return found
    raise IcsaraNotOnCaseError(f"El caso {case_id} no tiene el ICSARA {icsara_id}")


def answers(session: Session, case_id: int, icsara_id: int) -> list[Answer]:
    _round(session, case_id, icsara_id)
    return [
        Answer(a.observation_id, a.text, a.updated_at) for a in IcsaraAnswers(session).for_icsara(case_id, icsara_id)
    ]


def save(
    session: Session, case_id: int, icsara_id: int, observation_id: int, *, text: str, answered_by: str
) -> Answer | None:
    """Save the answer (``None`` when blank text cleared it)."""
    if cases.get_case(session, case_id).mode == READ_ONLY_MODE:
        raise CaseReadOnlyError("El expediente real es de solo lectura")
    if cases.lock_case(session, case_id).state not in ANSWERING:  # no file_adenda commits before this save
        raise AnswersClosedError("El caso no está esperando la Adenda: el ICSARA ya no recibe respuestas")
    found = _round(session, case_id, icsara_id)
    if observation_id not in {o.id for o in found.observations}:
        raise IcsaraNotOnCaseError(f"La observación {observation_id} no es del ICSARA {icsara_id}")
    repo = IcsaraAnswers(session)
    if not text.strip():
        repo.clear(case_id, observation_id)
        return None
    saved = repo.save(case_id, observation_id, text=text, answered_by=answered_by)
    return Answer(saved.observation_id, saved.text, saved.updated_at)
