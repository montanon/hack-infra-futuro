"""Data access for participation windows and the observations citizens file in them (S7, HIF-140).

An observation filed on the platform is stored the way the importers store one from e-SEIA: an
anonymous ``party`` (role ``observante-pac``, keyed by where it appears, never by name), a ``document``
that carries the text, and the ``citizen_observation`` row that links them to the window. All three
belong to the window's expediente. Repositories only flush: the caller's transaction commits.
"""

from collections.abc import Collection, Sequence
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import CitizenObservation, Document, Expediente, ParticipationProcess, Party, Project

OBSERVER_ROLE = "observante-pac"
# Where a platform observation's document and party are keyed: the client's idempotency key follows.
PLATFORM_REF = "plataforma/observacion/"


@dataclass(frozen=True)
class Window:
    process: ParticipationProcess
    observations: int


@dataclass(frozen=True)
class FiledObservation:
    observation: CitizenObservation
    text: str


class ParticipationRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def expediente_with_project(self, expediente_id: int) -> tuple[Expediente, Project] | None:
        row = self.session.execute(
            select(Expediente, Project)
            .join(Project, col(Project.id) == col(Expediente.project_id))
            .where(col(Expediente.id) == expediente_id)
        ).first()
        return None if row is None else (row[0], row[1])

    def project(self, project_id: int) -> Project | None:
        return self.session.get(Project, project_id)

    def windows(self, expediente_id: int) -> Sequence[Window]:
        """The expediente's participation rounds, earliest opening first (unscheduled last), each with
        how many observations it holds."""
        count = (
            select(func.count())
            .where(col(CitizenObservation.participation_process_id) == col(ParticipationProcess.id))
            .correlate(ParticipationProcess)
            .scalar_subquery()
        )
        rows = self.session.execute(
            select(ParticipationProcess, count)
            .where(col(ParticipationProcess.expediente_id) == expediente_id)
            .order_by(col(ParticipationProcess.opens_on).asc().nulls_last(), col(ParticipationProcess.id))
        ).all()
        return [Window(process=p, observations=n) for p, n in rows]

    def processes_of(self, expediente_ids: Collection[int]) -> dict[int, list[ParticipationProcess]]:
        """The participation rounds of each of these expedientes, in one query (no observation counts)."""
        found: dict[int, list[ParticipationProcess]] = {}
        if not expediente_ids:
            return found
        rows = self.session.scalars(
            select(ParticipationProcess)
            .where(col(ParticipationProcess.expediente_id).in_(expediente_ids))
            .order_by(col(ParticipationProcess.id))
        )
        for process in rows:
            found.setdefault(process.expediente_id, []).append(process)
        return found

    def process(self, process_id: int) -> ParticipationProcess | None:
        return self.session.get(ParticipationProcess, process_id)

    def by_key(self, expediente_id: int, idempotency_key: str) -> FiledObservation | None:
        """The observation already filed with this key on the expediente, if any."""
        row = self.session.execute(
            select(CitizenObservation, Document)
            .join(Document, col(Document.id) == col(CitizenObservation.document_id))
            .where(
                col(Document.expediente_id) == expediente_id,
                col(Document.source_ref) == PLATFORM_REF + idempotency_key,
            )
        ).first()
        if row is None:
            return None
        observation, document = row
        return FiledObservation(observation=observation, text=str(document.attributes.get("text", "")))

    def filed_by(self, expediente_id: int, filer_key: str, kinds: Collection[str]) -> bool:
        """Whether an observation with this filer key was filed in one of the expediente's windows of ``kinds``."""
        found = self.session.scalar(
            select(col(CitizenObservation.id))
            .join(
                ParticipationProcess, col(ParticipationProcess.id) == col(CitizenObservation.participation_process_id)
            )
            .where(
                col(ParticipationProcess.expediente_id) == expediente_id,
                col(ParticipationProcess.kind).in_(list(kinds)),
                col(CitizenObservation.filer_key) == filer_key,
            )
            .limit(1)
        )
        return found is not None

    def add_observation(
        self,
        process: ParticipationProcess,
        *,
        text: str,
        idempotency_key: str,
        submitted_at: datetime,
        filer_key: str | None,
    ) -> FiledObservation:
        ref = PLATFORM_REF + idempotency_key
        party = Party(
            expediente_id=process.expediente_id,
            kind="natural_person",
            role=OBSERVER_ROLE,
            appearance_ref=ref,
            label="Observación ciudadana enviada en la plataforma",
        )
        self.session.add(party)
        self.session.flush()
        document = Document(
            expediente_id=process.expediente_id,
            source_ref=ref,
            part="pac",
            sender_party_id=party.id,
            generated_at=submitted_at,
            attributes={"origin": "platform", "text": text},
        )
        self.session.add(document)
        self.session.flush()
        observation = CitizenObservation(
            participation_process_id=process.id,
            party_id=party.id,
            filer_key=filer_key,
            document_id=document.id,
            submitted_at=submitted_at,
        )
        self.session.add(observation)
        self.session.flush()
        return FiledObservation(observation=observation, text=text)
