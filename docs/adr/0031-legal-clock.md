# 0031. Count SEIA plazos on a Lean holiday calendar kept as sourced data, with an explicit stop-and-resume clock
- Status: Accepted
- Date: 2026-12-05
- Linear: HIF-18 (project "SEIA Orchestrator", milestone "Verified workflow kernel")

- Accepted 2026-12-06 (HIF-186): implemented in `formal/lean/Seia/Calendar.lean` and `formal/lean/Seia/ClockProofs.lean`.
## Context
Every plazo of Ley 19.300 and of the RSEIA is in días hábiles: Monday to Friday, holidays
excluded, counted from the day after notification (Ley 19.300 art. 88; RSEIA art. 23;
`.agents/skills/corpus/seia/overview.md`). The evaluation clock stops while the Adenda is awaited
and during a new participation round (`State.clockStopped` in the kernel, ADR-0018). To say when
a case's plazo lapses, the kernel needs a holiday calendar and clock arithmetic it can prove
things about.

Chile has no single holiday list in law. The days come from Ley 2.977 and later laws that add
days (Ley 20.148, Ley 20.299, Ley 21.357), move them (Ley 19.668, Ley 20.299), add a day in some
years (Ley 20.983, Código del Trabajo art. 35 ter) or declare one-off holidays (Ley 21.482). The
government's holiday API no longer resolves (2026-12-05). Regional holidays exist and the corpus
does not say whether they make a day inhábil for a SEIA plazo.

## Decision
We will keep the national holidays of 2021-2027 as data in `formal/lean/Seia/Calendar.lean`,
one row per holiday with the law that fixes it. The sources and the per-year checks live in the
corpus (`seia/holidays.md`). Lean proves that the rows are exactly the rules of those laws applied
to each year, plus three kinds of data that no rule computes: Easter, the solstice day and the
one-off laws (`holidays_follow_the_rules`). To change the calendar, edit the corpus and the Lean
rows together, rebuild (the proof fails if a row and its rule disagree), and run
`make gen-fsm`. A new year means adding its rows and widening `calendarEnd`. A one-off law means a
row and an entry in `oneOffHolidays`.

Días hábiles exist only inside the calendar. `addDiasHabiles`, `diasHabilesBetween` and
`isHabil` are total in Lean, and the theorems carry the premise "inside 2021-2027". The
generated Python raises `CalendarRangeError` outside it instead of treating unknown days as
ordinary ones. A plazo of 0 días is the notification day itself, which may be a
weekend; the "lands on a día hábil" theorem is for one día or more.

`Gen.lean` generates the holiday rows (with an `unverified` note on each row an official source
does not confirm), the calendar's years and the search bound from Lean. The Python algorithms
(`add_dias_habiles`, `dias_habiles_between`, `Clock`) are a template in `Gen.lean` that mirrors
the Lean definitions line for line, as the `step` function already does. The Lean proofs do not
cover that template; `tests/platform/test_seia_clock.py` and the e-SEIA counts guard it.

The clock is a value, not a state of the case: `Clock = {elapsed, running since | stopped since
reason}`. It starts on the day of notification. Stopping it on day `s` adds the días hábiles
after the start up to and including `s`. Only a kernel state whose `clockStopped` holds can stop
it, and that state is recorded as the reason. Resuming it on day `r` counts again from the day
after `r`. A clock cannot stop before the day it started running, nor resume
before the day it stopped, so no day is counted twice. Lean proves that a stopped clock does not advance, that stopping keeps what had run,
that resuming loses nothing and that a stopped clock has no deadline. Regional holidays, election
days on a weekday and 2028 onwards are out of the calendar (`holidays.md`, Gaps).

## Alternatives considered
- **Compute every holiday from rules, with no data**: Easter, the solstice and one-off laws are
  not rules. A wrong rule would also go unnoticed, because nothing would compare it with the
  published calendars. The data plus the proof that it equals the rules catches either mistake.
- **Holiday data only, with no rules in Lean**: simpler, but a mistyped date would pass silently.
- **A third-party holiday library or API in Python**: the calendar would then live outside the
  verified kernel and outside version control. The government's API is down.
- **Let days past 2027 count as ordinary weekdays**: plazos would silently ignore holidays that
  are not loaded yet. Refusing makes the missing year visible.

## Consequences
- Easier: every día hábil count cites its holidays' laws. The count matches e-SEIA's own on two
  benchmark cases (ST5: 249; HVDC Kimal - Lo Aguirre: 506). The Python cannot drift from Lean
  (`make check-fsm-drift`).
- Harder: someone must add each new year, and any one-off holiday law, before plazos reach it.
  The calendar ends on 2027-12-31.
- To watch: whether regional holidays count for SEIA plazos in their region, and whether the day
  of a stop counts and the day of resumption does not. The corpus does not settle either, so a
  lawyer should confirm both. If either changes, it changes `Clock.stop`, `Clock.resume` or the
  calendar, and the proofs say what still holds.
- Enforced by: the Lean build (`holidays_follow_the_rules` and the clock theorems in
  `Seia/ClockProofs.lean`, checked by `decide` in about 4 seconds), the drift check on
  `seia_fsm_gen.py`, and `tests/platform/test_seia_clock.py`.
