"""Reads of an expediente's ICSARAs and their observations (S5, design §5.7), for the role UIs."""

from dataclasses import dataclass

from sqlalchemy import ColumnElement, select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import Expediente, Icsara, Observation


@dataclass(frozen=True, slots=True)
class IcsaraWithObservations:
    icsara: Icsara
    observations: list[Observation]


class IcsaraReads:
    def __init__(self, session: Session) -> None:
        self.session = session

    def for_expediente(self, expediente_id: int) -> list[IcsaraWithObservations]:
        """Every ICSARA of the expediente, newest first, each with its observations in the order loaded."""
        return self._with_observations(col(Icsara.expediente_id) == expediente_id)

    def for_project(self, project_id: int, *, real_only: bool = False) -> list[IcsaraWithObservations]:
        """Every ICSARA of any expediente of the project, newest first; with ``real_only``, only those of its
        SEIA expedientes, never a simulation's own platform expediente."""
        of_project = select(col(Expediente.id)).where(col(Expediente.project_id) == project_id)
        if real_only:
            of_project = of_project.where(col(Expediente.origin) == "seia")
        return self._with_observations(col(Icsara.expediente_id).in_(of_project))

    def project_of(self, expediente_id: int) -> int | None:
        return self.session.scalars(
            select(col(Expediente.project_id)).where(col(Expediente.id) == expediente_id)
        ).one_or_none()

    def _with_observations(self, which: ColumnElement[bool]) -> list[IcsaraWithObservations]:
        icsaras = list(
            self.session.scalars(
                select(Icsara).where(which).order_by(col(Icsara.sequence).desc(), col(Icsara.id).desc())
            )
        )
        if not icsaras:
            return []
        by_icsara: dict[int, list[Observation]] = {i.id: [] for i in icsaras}
        for observation in self.session.scalars(
            select(Observation).where(col(Observation.icsara_id).in_(by_icsara)).order_by(col(Observation.id))
        ):
            by_icsara[observation.icsara_id].append(observation)
        return [IcsaraWithObservations(i, by_icsara[i.id]) for i in icsaras]
