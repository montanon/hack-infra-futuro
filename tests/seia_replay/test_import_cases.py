"""HIF-139: every SEIA expediente in a kernel end state gets an imported case, not a replayed one."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import CaseEvent, Expediente, Project, SeiaCase
from platform_api.services import cases
from platform_api.services.seia_fsm_gen import Actor, Event, State
from scripts.seia_replay.import_cases import ImportReport, import_batch
from scripts.seia_replay.replay import CASES

STATUSES = {
    9201: ("Aprobado", "EIA"),
    9202: ("Desistido", "DIA"),
    9203: ("No Admitido a Tramitación", "DIA"),
    9204: ("Rechazado", "EIA"),
    9205: ("Caducado", "DIA"),
    9206: ("Revocado", "DIA"),
    9207: ("No calificado", "DIA"),
    9208: ("En Calificación", "EIA"),
    9209: ("Abandonado", "DIA"),
    9210: ("Renuncia RCA", "DIA"),
}


def _expediente(session: Session, seia_id: int, status: str, instrument: str) -> Expediente:
    project = Project(key=f"seia:{seia_id}", name=f"Proyecto {seia_id}")
    session.add(project)
    session.flush()
    expediente = Expediente(
        project_id=project.id,
        seia_id=seia_id,
        name=f"{instrument} {seia_id}",
        instrument=instrument,
        listing_status=status,
    )
    session.add(expediente)
    session.flush()
    return expediente


def _import_all(session: Session, size: int = 1000) -> ImportReport:
    report = ImportReport()
    last: int | None = 0
    while last is not None:
        last = import_batch(session, last, size, report)
    return report


def _case_of(session: Session, expediente: Expediente) -> SeiaCase | None:
    return session.scalars(select(SeiaCase).where(col(SeiaCase.expediente_id) == expediente.id)).first()


def test_each_end_status_opens_a_case_at_its_state_behind_an_assumption_row(session: Session) -> None:
    stored = {seia: _expediente(session, seia, *spec) for seia, spec in STATUSES.items()}

    report = _import_all(session)

    expected = {
        9201: State.RCA_FAVOURABLE,
        9202: State.WITHDRAWN,
        9203: State.INADMISSIBLE,
        9204: State.RCA_UNFAVOURABLE,
        9205: State.RCA_LAPSED,
        9206: State.RCA_REVOKED,
    }
    for seia, state in expected.items():
        case = _case_of(session, stored[seia])
        assert case is not None, seia
        assert (case.mode, case.state, case.version) == ("replay", state.value, 1)
        [row] = cases.history(session, case.id)
        assert (row.seq, row.kind, row.event, row.actor, row.from_state, row.to_state) == (
            1,
            "assumption",
            None,
            None,
            state.value,
            state.value,
        )
        assert row.legal_source == f"SEIA snapshot 2026-12-02: ESTADO_EVALUACION={STATUSES[seia][0]}"
        assert case.facts == ["is_eia" if STATUSES[seia][1] == "EIA" else "is_dia"]
    assert sum(report.imported.values()) == 6


def test_a_status_with_no_end_state_gets_no_case_and_is_reported_status_only(session: Session) -> None:
    stored = {seia: _expediente(session, seia, *spec) for seia, spec in STATUSES.items()}

    report = _import_all(session)

    for seia in (9207, 9208, 9209, 9210):
        assert _case_of(session, stored[seia]) is None
    assert report.status_only == {"No calificado": 1, "En Calificación": 1, "Abandonado": 1, "Renuncia RCA": 1}


def test_reimporting_is_idempotent(session: Session) -> None:
    for seia, spec in STATUSES.items():
        _expediente(session, seia, *spec)
    _import_all(session)
    before = session.scalar(select(func.count()).select_from(CaseEvent))

    again = _import_all(session)

    assert sum(again.imported.values()) == 0
    assert again.had_case == 6
    assert session.scalar(select(func.count()).select_from(CaseEvent)) == before


def test_small_batches_import_every_expediente(session: Session) -> None:
    for seia, spec in STATUSES.items():
        _expediente(session, seia, *spec)
    report = _import_all(session, size=3)
    assert sum(report.imported.values()) == 6
    assert sum(report.status_only.values()) == 4


def test_no_benchmark_case_a_demo_seed_replays_is_ever_imported(session: Session) -> None:
    benchmarks = [_expediente(session, int(seia_id), "Aprobado", "EIA") for seia_id in CASES]
    report = _import_all(session)
    assert [_case_of(session, e) for e in benchmarks] == [None] * len(CASES)
    assert report.reserved == len(CASES) == 4


def test_an_imported_case_accepts_its_first_real_step_as_seq_2(session: Session) -> None:
    approved = _expediente(session, 9201, "Aprobado", "EIA")
    _import_all(session)
    case = _case_of(session, approved)
    assert case is not None

    stepped = cases.apply_event(
        session,
        case.id,
        Event.FILE_RECLAMACION,
        Actor.CITIZEN,
        idempotency_key="reclamacion-1",
        facts={"within_reclamacion_period", "actor_has_standing"},
    )

    assert (stepped.state, stepped.version) == (State.RECLAMACION_ON_FAVOURABLE.value, 2)
    assert [r.seq for r in cases.history(session, case.id)] == [1, 2]


def test_an_imported_case_lists_as_imported_until_it_takes_a_step(session: Session) -> None:
    approved = _expediente(session, 9201, "Aprobado", "EIA")
    _import_all(session)
    case = _case_of(session, approved)
    assert case is not None
    [row] = cases.list_cases(session, actor=None, limit=10, seia_id=9201)
    assert cases.is_imported(row) is True


def test_an_expediente_with_no_instrument_gets_no_instrument_fact(session: Session) -> None:
    unknown = _expediente(session, 9211, "Aprobado", "EIA")
    unknown.instrument = None
    session.flush()
    _import_all(session)
    case = _case_of(session, unknown)
    assert case is not None
    assert case.facts == []
