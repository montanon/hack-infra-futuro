"""The legal clock as generated from Lean (HIF-18, ADR-0023): días hábiles and the stopped clock.

Expected dates come from the laws that fix each holiday (`.agents/skills/corpus/seia/holidays.md`)
and from e-SEIA's own counts of días hábiles (`benchmark-cases.md`), not from the generated code.
"""

from datetime import date, timedelta

import pytest

from platform_api.services import seia_fsm_gen as fsm


def test_the_calendar_covers_2021_to_2027() -> None:
    assert date(2021, 1, 1) == fsm.CALENDAR_START
    assert date(2027, 12, 31) == fsm.CALENDAR_END


def test_every_holiday_cites_the_law_that_fixes_it() -> None:
    assert fsm.HOLIDAYS
    assert all(h.legal_source for h in fsm.HOLIDAYS)
    assert all(fsm.CALENDAR_START <= h.day <= fsm.CALENDAR_END for h in fsm.HOLIDAYS)


@pytest.mark.parametrize(
    ("day", "law"),
    [
        (date(2022, 9, 16), "Ley 21.482"),  # one-off national holiday
        (date(2023, 1, 2), "Ley 20.983"),  # 1 January 2023 was a Sunday
        (date(2024, 9, 20), "Código del Trabajo art. 35 ter"),  # 18-19 September on Wed-Thu
        (date(2027, 9, 17), "Ley 20.983"),  # 18-19 September 2027 on Sat-Sun
        (date(2023, 10, 27), "Ley 20.299"),  # 31 October 2023 a Tuesday: the Friday before
        (date(2022, 6, 27), "Ley 19.668"),  # 29 June 2022 a Wednesday: back to Monday
        (date(2021, 6, 21), "Ley 21.357"),  # the solstice holiday, fixed for 2021
    ],
)
def test_holidays_moved_by_law_fall_where_the_law_puts_them(day: date, law: str) -> None:
    holiday = next(h for h in fsm.HOLIDAYS if h.day == day)

    assert law in holiday.legal_source
    assert not fsm.is_dia_habil(day)


def test_weekends_are_not_dias_habiles_and_ordinary_weekdays_are() -> None:
    assert not fsm.is_dia_habil(date(2024, 4, 20))  # Saturday
    assert not fsm.is_dia_habil(date(2024, 4, 21))  # Sunday
    assert fsm.is_dia_habil(date(2024, 4, 22))  # Monday


def test_a_plazo_is_counted_from_the_day_after_notification() -> None:
    assert fsm.add_dias_habiles(date(2024, 4, 22), 1) == date(2024, 4, 23)
    assert fsm.add_dias_habiles(date(2024, 4, 22), 0) == date(2024, 4, 22)


def test_a_plazo_skips_the_fiestas_patrias_holidays_and_the_weekend() -> None:
    # 18, 19 and 20 September 2024 are holidays, 21-22 a weekend.
    assert fsm.add_dias_habiles(date(2024, 9, 17), 1) == date(2024, 9, 23)


def test_a_plazo_skips_a_one_off_holiday() -> None:
    # 16 September 2022 (Ley 21.482), the weekend, and 19 September.
    assert fsm.add_dias_habiles(date(2022, 9, 15), 1) == date(2022, 9, 20)


def test_a_plazo_crosses_the_new_year() -> None:
    assert fsm.add_dias_habiles(date(2023, 12, 29), 1) == date(2024, 1, 2)


def test_a_ten_dia_plazo_skips_two_weekends_and_a_holiday() -> None:
    # Notified Thursday 2025-04-10; Good Friday 2025-04-18 is a holiday.
    assert fsm.add_dias_habiles(date(2025, 4, 10), 10) == date(2025, 4, 25)


@pytest.mark.parametrize(
    ("start", "end", "habiles"),
    [
        # ST5: Presentación 2024-04-18 to Plazo Evaluación 2025-04-21; e-SEIA counts 78 + 171.
        (date(2024, 4, 18), date(2025, 4, 21), 249),
        # HVDC Kimal - Lo Aguirre: 2023-10-31 to 2025-11-13; e-SEIA counts 167 + 339.
        (date(2023, 10, 31), date(2025, 11, 13), 506),
    ],
)
def test_the_count_of_dias_habiles_matches_e_seia(start: date, end: date, habiles: int) -> None:
    assert fsm.dias_habiles_between(start, end) == habiles


def test_counting_undoes_adding() -> None:
    start = date(2021, 1, 1)
    for n in (0, 1, 5, 60, 120, 400):
        assert fsm.dias_habiles_between(start, fsm.add_dias_habiles(start, n)) == n


def test_a_plazo_never_ends_on_a_weekend_or_a_holiday() -> None:
    holidays = {h.day for h in fsm.HOLIDAYS}
    day = date(2021, 1, 1)
    while day < date(2027, 12, 1):
        end = fsm.add_dias_habiles(day, 3)
        assert end.weekday() < 5
        assert end not in holidays
        day += timedelta(days=11)


def test_dates_outside_the_calendar_are_refused() -> None:
    with pytest.raises(fsm.CalendarRangeError):
        fsm.add_dias_habiles(date(2020, 12, 31), 1)
    with pytest.raises(fsm.CalendarRangeError):
        fsm.add_dias_habiles(date(2027, 12, 30), 5)
    with pytest.raises(fsm.CalendarRangeError):
        fsm.dias_habiles_between(date(2027, 1, 4), date(2028, 1, 10))
    with pytest.raises(fsm.CalendarRangeError):
        fsm.is_dia_habil(date(2028, 1, 3))


def test_a_running_clock_counts_dias_habiles_from_the_day_after_it_starts() -> None:
    clock = fsm.Clock.start(date(2024, 4, 22))

    assert clock.elapsed_at(date(2024, 4, 22)) == 0
    assert clock.elapsed_at(date(2024, 4, 26)) == 4
    assert clock.deadline(5) == date(2024, 4, 29)


def test_the_clock_does_not_advance_while_stopped() -> None:
    clock = fsm.Clock.start(date(2024, 4, 22))
    stopped = clock.stop(date(2024, 4, 24), fsm.State.AWAITING_ADENDA)

    assert stopped is not None
    assert stopped.status == fsm.ClockStopped(date(2024, 4, 24), fsm.State.AWAITING_ADENDA)
    assert stopped.elapsed_at(date(2024, 4, 24)) == 2
    assert stopped.elapsed_at(date(2024, 12, 31)) == 2
    assert stopped.deadline(10) is None


def test_a_resumed_clock_goes_on_from_where_it_stopped() -> None:
    stopped = fsm.Clock.start(date(2024, 4, 22)).stop(date(2024, 4, 24), fsm.State.AWAITING_ADENDA)
    assert stopped is not None
    resumed = stopped.resume(date(2024, 5, 6))

    assert resumed is not None
    assert resumed.status == fsm.ClockRunning(date(2024, 5, 6))
    assert resumed.elapsed_at(date(2024, 5, 6)) == 2
    assert resumed.elapsed_at(date(2024, 5, 7)) == 3
    assert resumed.deadline(5) == date(2024, 5, 9)


def test_only_a_state_that_stops_the_clock_can_stop_it() -> None:
    clock = fsm.Clock.start(date(2024, 4, 22))

    assert clock.stop(date(2024, 4, 24), fsm.State.ADENDA_REVIEW) is None
    assert clock.stop(date(2024, 4, 24), fsm.State.NEW_PARTICIPATION_ROUND) is not None


def test_a_stopped_clock_cannot_stop_again_and_a_running_one_cannot_resume() -> None:
    clock = fsm.Clock.start(date(2024, 4, 22))
    stopped = clock.stop(date(2024, 4, 24), fsm.State.AWAITING_ADENDA)
    assert stopped is not None

    assert stopped.stop(date(2024, 4, 25), fsm.State.AWAITING_ADENDA) is None
    assert clock.resume(date(2024, 4, 25)) is None


def test_the_python_calendar_bounds_come_from_the_lean_holiday_years() -> None:
    years = {h.day.year for h in fsm.HOLIDAYS}

    assert date(min(years), 1, 1) == fsm.CALENDAR_START
    assert date(max(years), 12, 31) == fsm.CALENDAR_END


def test_holidays_not_confirmed_by_an_official_source_say_why() -> None:
    by_day = {h.day: h for h in fsm.HOLIDAYS}

    assert by_day[date(2027, 6, 21)].unverified  # solstice, and 2027 is still ahead
    assert by_day[date(2024, 6, 20)].unverified  # solstice date from the press, not SHOA
    assert by_day[date(2025, 5, 1)].unverified  # Ley 19.973 presupposes the holiday
    assert by_day[date(2027, 1, 1)].unverified  # future year: one-off laws may still come
    assert not by_day[date(2022, 9, 16)].unverified  # Ley 21.482, read on leychile.cl
    assert not by_day[date(2021, 6, 21)].unverified  # fixed by Ley 21.357 itself


def test_a_clock_cannot_stop_or_resume_before_the_day_it_last_changed() -> None:
    clock = fsm.Clock.start(date(2024, 4, 22))
    assert clock.stop(date(2024, 4, 19), fsm.State.AWAITING_ADENDA) is None

    stopped = clock.stop(date(2024, 4, 24), fsm.State.AWAITING_ADENDA)
    assert stopped is not None
    assert stopped.resume(date(2024, 4, 10)) is None
