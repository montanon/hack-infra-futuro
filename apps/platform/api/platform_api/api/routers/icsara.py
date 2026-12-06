"""The ICSARAs of a case and their observations (HIF-142; the evaluador UI, HIF-141, reads it too)."""

from datetime import date, datetime
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Path, status
from pydantic import BaseModel, Field

from platform_api.api.auth import CallerDep
from platform_api.api.deps import UNAUTHENTICATED, CaseId, DbDep, ReadDep
from platform_api.services import auth, case_ownership, cases, icsara, icsara_answers

router = APIRouter(tags=["icsara"])


class ObservationOut(BaseModel):
    id: int
    obs_key: str = Field(description="As the gold sets key it: R1-C1-001.")
    chapter_no: str = Field(description="As printed: '1', '10' or a Roman 'XVII'.")
    chapter_title: str | None
    number: str
    text: str | None = Field(description="SEA's official text, when loaded (private submodule only).")


class IcsaraOut(BaseModel):
    id: int
    sequence: int = Field(description="1, 2, 3... in the order issued.")
    kind: str = Field(description="icsara, complementario or additional.")
    answer_due_on: date | None
    observations: list[ObservationOut]


@router.get(
    "/cases/{case_id}/icsara",
    operation_id="listCaseIcsaras",
    responses={404: {"description": "No such case"}},
)
def list_case_icsaras(case_id: Annotated[int, Path(ge=1, le=2**63 - 1)], session: ReadDep) -> list[IcsaraOut]:
    """Every ICSARA of the case's expediente, newest first, each with its observations. Empty when the
    case has none yet."""
    try:
        found = icsara.for_case(session, case_id)
    except cases.CaseNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return [
        IcsaraOut(
            id=item.icsara.id,
            sequence=item.icsara.sequence,
            kind=item.icsara.kind,
            answer_due_on=item.icsara.answer_due_on,
            observations=[
                ObservationOut(
                    id=o.id,
                    obs_key=o.obs_key,
                    chapter_no=o.chapter_no,
                    chapter_title=o.chapter_title,
                    number=o.number,
                    text=o.text,
                )
                for o in item.observations
            ],
        )
        for item in found
    ]


class AnswerOut(BaseModel):
    observation_id: int
    text: str
    updated_at: datetime


class IcsaraAnswersOut(BaseModel):
    answers: list[AnswerOut] = Field(
        description="The case's answers, in the observations' order; unanswered ones are absent."
    )


class AnswerIn(BaseModel):
    text: str = Field(max_length=icsara_answers.MAX_ANSWER, description="Blank text clears the answer.")


_ANSWERS_ERRORS: dict[int | str, dict[str, Any]] = {
    **UNAUTHENTICATED,
    403: {"description": "Only the titular writes the answers; the titular and the evaluador read them"},
    404: {"description": "No such case, or the ICSARA or observation is not the case's"},
}
_READERS = ("titular", "sea")


def _answers_out(found: list[icsara_answers.Answer]) -> IcsaraAnswersOut:
    return IcsaraAnswersOut(
        answers=[AnswerOut(observation_id=a.observation_id, text=a.text, updated_at=a.updated_at) for a in found]
    )


@router.get(
    "/cases/{case_id}/icsara/{icsara_id}/answers",
    operation_id="listIcsaraAnswers",
    responses=_ANSWERS_ERRORS,
)
def list_icsara_answers(case_id: CaseId, icsara_id: CaseId, session: ReadDep, caller: CallerDep) -> IcsaraAnswersOut:
    """The titular's answers to one of the case's ICSARAs (HIF-213): the titular's draft, and what the
    evaluador reads."""
    if not any(auth.may_act_as(caller, actor) for actor in _READERS):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Solo el titular y el evaluador leen las respuestas"
        )
    try:
        if not auth.may_act_as(caller, "sea"):
            case_ownership.require_titular_owner(session, case_id, caller)
        return _answers_out(icsara_answers.answers(session, case_id, icsara_id))
    except case_ownership.NotCaseOwnerError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except (cases.CaseNotFoundError, icsara_answers.IcsaraNotOnCaseError) as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.put(
    "/cases/{case_id}/icsara/{icsara_id}/answers/{observation_id}",
    operation_id="saveIcsaraAnswer",
    responses={
        **_ANSWERS_ERRORS,
        409: {
            "description": "The case is a real expediente (replay), which is read-only, or does not await the "
            "Adenda (no ICSARA yet, the Adenda filed, or past it)"
        },
    },
)
def save_icsara_answer(
    case_id: CaseId, icsara_id: CaseId, observation_id: CaseId, *, payload: AnswerIn, db: DbDep, caller: CallerDep
) -> IcsaraAnswersOut:
    """Save the titular's answer to one observation, replacing any earlier one; blank text clears it.
    Returns all the case's answers to the ICSARA, as the GET would."""
    if not auth.may_act_as(caller, "titular"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Solo el titular responde el ICSARA")
    try:
        with db.transaction() as session:
            case_ownership.require_titular_owner(session, case_id, caller)
            icsara_answers.save(session, case_id, icsara_id, observation_id, text=payload.text, answered_by=caller.sub)
            return _answers_out(icsara_answers.answers(session, case_id, icsara_id))
    except case_ownership.NotCaseOwnerError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except (cases.CaseNotFoundError, icsara_answers.IcsaraNotOnCaseError) as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except icsara_answers.CaseReadOnlyError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except icsara_answers.AnswersClosedError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
