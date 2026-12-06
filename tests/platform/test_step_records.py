"""HIF-217: a kernel step on a live or simulation case creates the record it stands for, in the step's
transaction, so a case that was never seeded works through the app.

- Opening a PAC, a PCPI or a new round opens its participation window from the step's day, for the
  legal term (corpus `seia/participation.md`): PAC 60 días on an EIA (Ley 19.300 art. 29), 20 on a
  DIA (art. 30 bis); a new round 30 on an EIA (RSEIA art. 92), 10 on a DIA (art. 96); a PCPI has no
  fixed term (RSEIA art. 85) and stays open until the SEA closes it.
- Issuing an ICSARA records it, numbered in order: the ICSARA, then the complementario (RSEIA arts.
  38, 41, 43).

A replay or an imported case is the SEIA's record: its windows and ICSARAs come from its documents.
"""

from datetime import UTC, date, datetime

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import Document, Expediente, Icsara, ParticipationProcess, Project, SeiaCase
from platform_api.services import cases, participation
from platform_api.services import seia_fsm_gen as fsm
from platform_api.services.notifications import fanout

E, A, S = fsm.Event, fsm.Actor, fsm.State
STEP_DAY = date(2026, 12, 7)  # a Monday
AT = datetime(2026, 12, 7, 15, tzinfo=UTC)  # 12:00 in Chile, the same day


def _case(session: Session, *, facts: set[str], state: fsm.State = S.ADMITTED, mode: str = "simulation") -> SeiaCase:
    project = Project(key=f"seia:records-{len(facts)}-{state.value}-{mode}", name="Synthetic")
    session.add(project)
    session.flush()
    expediente = Expediente(project_id=project.id, origin="platform", name="Synthetic (simulación)")
    session.add(expediente)
    session.flush()
    return cases.open_case(session, expediente_id=expediente.id, mode=mode, state=state, facts=facts)


def _step(
    session: Session, case: SeiaCase, event: fsm.Event, facts: frozenset[str] = frozenset(), actor: fsm.Actor = A.SEA
) -> None:
    key = f"{event.value}-{cases.get_case(session, case.id).version}"
    cases.apply_event(session, case.id, event, actor, idempotency_key=key, facts=facts, occurred_at=AT)


def _windows(session: Session, case: SeiaCase) -> list[ParticipationProcess]:
    return list(
        session.scalars(
            select(ParticipationProcess)
            .where(col(ParticipationProcess.expediente_id) == case.expediente_id)
            .order_by(col(ParticipationProcess.id))
        )
    )


def _icsaras(session: Session, case: SeiaCase) -> list[Icsara]:
    return list(
        session.scalars(
            select(Icsara).where(col(Icsara.expediente_id) == case.expediente_id).order_by(col(Icsara.sequence))
        )
    )


@pytest.mark.parametrize(("kind", "days"), [("is_eia", 60), ("is_dia", 20)])
def test_opening_the_pac_opens_its_window_for_the_legal_term(session: Session, kind: str, days: int) -> None:
    case = _case(session, facts={kind, "pac_due"})

    _step(session, case, E.OPEN_PAC)

    [window] = _windows(session, case)
    assert (window.kind, window.round) == ("pac", None)
    assert window.opens_on == STEP_DAY
    assert window.closes_on == fsm.add_dias_habiles(STEP_DAY, days)


def test_opening_the_pcpi_opens_a_window_with_no_fixed_term(session: Session) -> None:
    case = _case(session, facts={"is_eia", "indigenous_directly_affected"})

    _step(session, case, E.OPEN_PCPI)

    [window] = _windows(session, case)
    assert (window.kind, window.opens_on, window.closes_on) == ("pcpi", STEP_DAY, None)


def test_a_new_round_opens_its_numbered_window(session: Session) -> None:
    case = _case(session, facts={"is_eia"}, state=S.ADENDA_REVIEW)

    _step(session, case, E.OPEN_NEW_PARTICIPATION_ROUND, frozenset({"adenda_substantive", "new_round_due"}))

    [window] = _windows(session, case)
    assert (window.kind, window.round) == ("pac_new_round", 1)
    assert window.closes_on == fsm.add_dias_habiles(STEP_DAY, 30)


def test_a_window_already_on_record_is_kept_not_duplicated(session: Session) -> None:
    case = _case(session, facts={"is_dia", "pac_due"})
    assert case.expediente_id is not None
    seeded = ParticipationProcess(
        expediente_id=case.expediente_id, kind="pac", opens_on=date(2026, 12, 1), closes_on=date(2026, 12, 30)
    )
    session.add(seeded)
    session.flush()

    _step(session, case, E.OPEN_PAC)

    assert [(w.id, w.opens_on) for w in _windows(session, case)] == [(seeded.id, date(2026, 12, 1))]


def test_issuing_icsaras_records_them_in_order(session: Session) -> None:
    case = _case(session, facts={"is_eia"})

    _step(session, case, E.ISSUE_ICSARA)
    _step(session, case, E.FILE_ADENDA, actor=A.TITULAR)
    _step(session, case, E.ISSUE_ICSARA)

    first, second = _icsaras(session, case)
    assert [(i.sequence, i.kind) for i in (first, second)] == [(1, "icsara"), (2, "complementario")]
    document = session.get(Document, first.document_id)
    assert document is not None
    assert document.expediente_id == case.expediente_id
    assert document.attributes["origin"] == "platform"


def test_a_case_on_the_seias_record_gets_its_records_from_its_documents(session: Session) -> None:
    case = _case(session, facts={"is_dia", "pac_due"}, mode="replay")

    _step(session, case, E.OPEN_PAC)
    _step(session, case, E.ISSUE_ICSARA)

    assert _windows(session, case) == []
    assert _icsaras(session, case) == []


def test_a_refused_step_creates_nothing(session: Session) -> None:
    case = _case(session, facts={"is_dia"})  # no pac_due: the kernel refuses open_pac

    with pytest.raises(cases.StepRejectedError):
        _step(session, case, E.OPEN_PAC)

    assert _windows(session, case) == []


def test_an_icsara_already_on_record_is_the_one_the_step_issues(session: Session) -> None:
    # A simulation seeded with the real first ICSARA (its observations): the first step issues that one.
    case = _case(session, facts={"is_eia"})
    assert case.expediente_id is not None
    document = Document(expediente_id=case.expediente_id, source_ref="seed/icsara/1", attributes={})
    session.add(document)
    session.flush()
    session.add(Icsara(expediente_id=case.expediente_id, document_id=document.id, sequence=1, kind="icsara"))
    session.flush()

    _step(session, case, E.ISSUE_ICSARA)

    assert [(i.sequence, i.document_id) for i in _icsaras(session, case)] == [(1, document.id)]


def test_a_seeded_new_round_is_the_one_the_step_opens(session: Session) -> None:
    case = _case(session, facts={"is_eia"}, state=S.ADENDA_REVIEW)
    assert case.expediente_id is not None
    seeded = ParticipationProcess(expediente_id=case.expediente_id, kind="pac_new_round", round=1, opens_on=STEP_DAY)
    session.add(seeded)
    session.flush()

    _step(session, case, E.OPEN_NEW_PARTICIPATION_ROUND, frozenset({"adenda_substantive", "new_round_due"}))

    assert [(w.id, w.round) for w in _windows(session, case)] == [(seeded.id, 1)]


def test_a_repeated_step_creates_its_record_once(session: Session) -> None:
    case = _case(session, facts={"is_eia"})
    for _ in range(2):
        cases.apply_event(session, case.id, E.ISSUE_ICSARA, A.SEA, idempotency_key="same", occurred_at=AT)

    assert len(_icsaras(session, case)) == 1


def test_a_step_that_fails_after_its_record_leaves_no_record(session: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    case = _case(session, facts={"is_dia", "pac_due"})

    def fail(*_args: object, **_kwargs: object) -> None:
        raise RuntimeError("notification failed")

    monkeypatch.setattr(fanout, "on_step", fail)
    with pytest.raises(RuntimeError):
        _step(session, case, E.OPEN_PAC)

    assert _windows(session, case) == []


def test_a_term_past_the_holiday_calendar_opens_the_window_without_a_closing_day(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    case = _case(session, facts={"is_dia", "pac_due"})

    def out_of_range(_start: date, _n: int) -> date:
        raise fsm.CalendarRangeError("past the calendar")

    monkeypatch.setattr(fsm, "add_dias_habiles", out_of_range)
    _step(session, case, E.OPEN_PAC)

    [window] = _windows(session, case)
    assert (window.opens_on, window.closes_on) == (STEP_DAY, None)


def test_admitting_an_eia_opens_its_pac_window(session: Session) -> None:
    # An EIA's PAC runs from admission (Ley 19.300 art. 29): without its window a vecino could never observe.
    case = _case(session, facts={"is_eia"}, state=S.FILED, mode="live")

    _step(session, case, E.ADMIT)

    [window] = _windows(session, case)
    assert (window.kind, window.round, window.opens_on) == ("pac", None, STEP_DAY)
    assert window.closes_on == fsm.add_dias_habiles(STEP_DAY, 60)


def test_a_registered_eia_filed_and_admitted_takes_observations(session: Session) -> None:
    case = _case(session, facts=set(), state=S.IDEA, mode="live")
    _step(session, case, E.ASSESS_LISTED, actor=A.TITULAR)
    _step(session, case, E.FILE_EIA, actor=A.TITULAR)

    _step(session, case, E.ADMIT)

    [window] = _windows(session, case)
    filed = participation.submit(
        session, case.id, window.id, text="Observación de prueba", idempotency_key="obs-1", now=AT, filer_sub="vecina"
    )
    assert filed.observation.participation_process_id == window.id


def test_admitting_a_dia_opens_no_window(session: Session) -> None:
    # A DIA's PAC opens only once ordered (Ley 19.300 art. 30 bis): open_pac opens it.
    case = _case(session, facts={"is_dia"}, state=S.FILED, mode="live")

    _step(session, case, E.ADMIT)

    assert _windows(session, case) == []


def test_admitting_an_eia_whose_pac_is_on_record_keeps_that_window(session: Session) -> None:
    case = _case(session, facts={"is_eia"}, state=S.FILED)
    assert case.expediente_id is not None
    seeded = ParticipationProcess(
        expediente_id=case.expediente_id, kind="pac", opens_on=date(2026, 12, 1), closes_on=date(2026, 12, 30)
    )
    session.add(seeded)
    session.flush()

    _step(session, case, E.ADMIT)

    assert [(w.id, w.opens_on) for w in _windows(session, case)] == [(seeded.id, date(2026, 12, 1))]
