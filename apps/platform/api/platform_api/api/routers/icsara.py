"""The ICSARAs of a case and their observations (HIF-142; the evaluador UI, HIF-141, reads it too)."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, status
from pydantic import BaseModel, Field

from platform_api.api.deps import ReadDep
from platform_api.services import cases, icsara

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
