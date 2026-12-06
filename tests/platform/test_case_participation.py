"""HIF-168: `participation_closed` is derived from the case's history at each step, never stored
(docs/design/data-model.md; the TLA spec's ParticipationClosed: no PAC or PCPI due or open).

An EIA's PAC is open from admission until it closes (Ley 19.300 art. 29); a DIA's only once ordered
(art. 30 bis). A PCPI is open from its start to its end (RSEIA art. 85); a new round likewise
(RSEIA arts. 92, 96). The ICE needs every one closed.
"""

import pytest

from hif_db.models import CaseEvent
from platform_api.services import cases

EIA, DIA = frozenset({"is_eia"}), frozenset({"is_dia"})


def log(*events: str) -> list[CaseEvent]:
    return [
        CaseEvent(seq=n, kind="step", event=e, from_state="admitted", kernel_sha256="k", idempotency_key=f"k{n}")
        for n, e in enumerate(events, start=1)
    ]


def test_an_eias_pac_is_open_from_admission_until_it_closes() -> None:
    assert not cases.participation_closed(log("issue_icsara", "file_adenda"), EIA)
    assert cases.participation_closed(log("issue_icsara", "file_adenda", "close_pac"), EIA)


def test_a_dia_that_never_had_a_pac_has_participation_closed() -> None:
    assert cases.participation_closed(log("admit", "issue_icsara", "file_adenda"), DIA)


def test_a_dias_pac_is_open_once_ordered_until_it_closes_or_its_period_ends() -> None:
    assert not cases.participation_closed(log("admit", "request_pac", "open_pac"), DIA)
    assert cases.participation_closed(log("admit", "open_pac", "close_pac"), DIA)
    assert cases.participation_closed(log("admit", "open_pac", "pac_period_ends"), DIA)


def test_closing_the_pac_leaves_participation_open_while_the_pcpi_runs() -> None:
    history = log("open_pcpi", "close_pac")

    assert not cases.participation_closed(history, EIA)
    assert cases.participation_closed(history, EIA, kind=cases.Window.PAC)
    assert not cases.participation_closed(history, EIA, kind=cases.Window.PCPI)
    assert cases.participation_closed(log("open_pcpi", "close_pac", "close_pcpi"), EIA)


def test_a_new_round_reopens_participation_until_it_closes() -> None:
    closed = ["close_pac", "file_adenda"]

    assert not cases.participation_closed(log(*closed, "open_new_participation_round"), EIA)
    assert cases.participation_closed(
        log(*closed, "open_new_participation_round", "close_new_participation_round"), EIA
    )


def test_a_reopened_pac_is_open_again() -> None:
    assert not cases.participation_closed(log("open_pac", "close_pac", "open_pac"), DIA)


def test_a_window_opened_on_a_date_ignores_closes_before_it() -> None:
    from datetime import UTC, datetime

    early, opened, late = (datetime(2024, m, 1, tzinfo=UTC) for m in (1, 3, 5))
    history = log("close_pac")
    history[0].occurred_at = early
    assert not cases.participation_closed(history, DIA, kind=cases.Window.PAC, opened_on=opened)
    history[0].occurred_at = late
    assert cases.participation_closed(history, DIA, kind=cases.Window.PAC, opened_on=opened)


def test_a_caller_cannot_assert_participation_closed() -> None:
    assert "participation_closed" not in cases.guard_facts(
        log("issue_icsara"), EIA | {"participation_closed"}, on=cases.legal_day(None)
    )


def test_a_pcpi_that_is_due_blocks_the_ice_until_it_closes() -> None:
    # TLA ParticipationClosed: pcpi not in {due, open}; the instructivo: no ICE before it ends.
    due = EIA | {"indigenous_directly_affected"}

    assert not cases.participation_closed(log("close_pac"), due)
    assert cases.participation_closed(log("close_pac", "open_pcpi", "close_pcpi"), due)


def test_a_dia_never_has_a_pcpi_due() -> None:
    assert cases.participation_closed(log("issue_icsara"), DIA | {"indigenous_directly_affected"})


def test_a_dias_pac_already_ordered_is_open_until_it_closes() -> None:
    ordered = DIA | {"pac_due"}

    assert not cases.participation_closed(log("issue_icsara"), ordered)
    assert cases.participation_closed(log("issue_icsara", "close_pac"), ordered)


def test_a_window_date_must_carry_its_timezone() -> None:
    from datetime import UTC, datetime

    naive = datetime(2024, 3, 1, tzinfo=UTC).replace(tzinfo=None)
    with pytest.raises(ValueError, match="timezone"):
        cases.participation_closed(log("close_pac"), DIA, kind=cases.Window.PAC, opened_on=naive)


def test_a_step_with_no_time_yet_counts_for_a_dated_window() -> None:
    from datetime import UTC, datetime

    opened = datetime(2024, 3, 1, tzinfo=UTC)
    assert cases.participation_closed(log("close_pac"), DIA, kind=cases.Window.PAC, opened_on=opened)
