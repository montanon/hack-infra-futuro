import Seia

/-!
# Python generator (ADR-0018)

Prints the body of `apps/platform/api/platform_api/services/seia_fsm_gen.py` from the Lean table. `scripts/gen_fsm.py`
adds the header with the Lean sources' hash and formats the result.
-/
open Seia

def pyStr (s : String) : String :=
  "\"" ++ (s.replace "\\" "\\\\" |>.replace "\"" "\\\"" |>.replace "\n" "\\n") ++ "\""

def enumClass (name doc : String) (members : List String) : String :=
  let lines := members.map fun m => s!"    {m.toUpper} = {pyStr m}"
  s!"class {name}(StrEnum):\n    \"\"\"{doc}\"\"\"\n\n" ++ "\n".intercalate lines ++ "\n"

def pyTuple (xs : List String) : String :=
  match xs with
  | [] => "()"
  | [x] => s!"({pyStr x},)"
  | _ => "(" ++ ", ".intercalate (xs.map pyStr) ++ ")"

def row (t : Transition) : String :=
  s!"    Transition(State.{t.source.py.toUpper}, Event.{t.event.py.toUpper}, Actor.{t.actor.py.toUpper}, " ++
  s!"State.{t.target.py.toUpper}, {pyStr t.legalSource}, {pyTuple t.guards}, {if t.inferred then "True" else "False"}),"

def body : String :=
  "\"\"\"The SEIA workflow kernel, generated from the Lean transition table (ADR-0018).\"\"\"\n\n" ++
  "from dataclasses import dataclass\nfrom datetime import date, timedelta\nfrom enum import StrEnum\n\n\n" ++
  enumClass "Actor" "Who can fire an event." (Actor.all.map Actor.py) ++ "\n\n" ++
  enumClass "State" "Where a case is." (State.all.map State.py) ++ "\n\n" ++
  enumClass "Event" "What happens to a case." (Event.all.map Event.py) ++ "\n\n" ++
  "@dataclass(frozen=True)\nclass Transition:\n    \"\"\"One row: from source, actor fires event and the case moves to target.\"\"\"\n\n" ++
  "    source: State\n    event: Event\n    actor: Actor\n    target: State\n    legal_source: str\n" ++
  "    guards: tuple[str, ...]\n    inferred: bool\n\n\n" ++
  "@dataclass(frozen=True)\nclass Rejection:\n    \"\"\"Why a step is not allowed, and the rule that says so (None: no rule has this event here).\"\"\"\n\n" ++
  "    reason: str\n    legal_source: str | None\n\n\n" ++
  "TERMINAL: frozenset[State] = frozenset({" ++ ", ".intercalate ((State.all.filter (·.terminal)).map fun st => s!"State.{st.py.toUpper}") ++ "})\n" ++
  "\"\"\"Dead ends: no event moves the case on.\"\"\"\n\n" ++
  "CLOCK_STOPPED: frozenset[State] = frozenset({" ++ ", ".intercalate ((State.all.filter (·.clockStopped)).map fun st => s!"State.{st.py.toUpper}") ++ "})\n" ++
  "\"\"\"States in which the legal clock does not run.\"\"\"\n\n" ++
  "RECURSO_EVENTS: frozenset[Event] = frozenset({" ++ ", ".intercalate ((Event.all.filter fun e => recursos.any (·.event == e)).map fun e => s!"Event.{e.py.toUpper}") ++ "})\n" ++
  "\"\"\"The recursos of Ley 19.880 (`Seia.recursos`): open to a party in almost every state, so a case\nwhere one is merely possible is not waiting on anyone.\"\"\"\n\n" ++
  "KERNEL_SHA256: str = \"@KERNEL_SHA256@\"\n" ++
  "\"\"\"The sha256 of the Lean sources this file was generated from; filled in by scripts/gen_fsm.py.\"\"\"\n\n" ++
  "TABLE: tuple[Transition, ...] = (\n" ++ "\n".intercalate (table.map row) ++ "\n)\n\n\n" ++
  "def step(\n    state: State, event: Event, actor: Actor, facts: frozenset[str] = frozenset()\n) -> Transition | Rejection:\n" ++
  "    \"\"\"One step, as `Seia.step` in Lean: the row matching state, event and actor whose guards all hold.\n\n" ++
  "    `facts` are the case facts the guards name; the caller computes them from the case. The row\n" ++
  "    is what a case history records, with `KERNEL_SHA256`.\n    \"\"\"\n" ++
  "    if LAW_BEFORE_21850 in facts and LAW_FROM_21850 in facts:\n" ++
  "        return Rejection(\"the facts name both the law before Ley 21.850 and the law from it\", \"Ley 21.850\")\n" ++
  "    rows = [t for t in TABLE if t.source is state and t.event is event]\n" ++
  "    mine = [t for t in rows if t.actor is actor]\n" ++
  "    for t in mine:\n        if all(g in facts for g in t.guards):\n            return t\n" ++
  "    if mine:\n" ++
  "        missing = \", \".join(sorted(set(mine[0].guards) - facts))\n" ++
  "        return Rejection(f\"{event.value} in state {state.value} requires: {missing}\", mine[0].legal_source)\n" ++
  "    if rows:\n" ++
  "        allowed = \", \".join(sorted({t.actor.value for t in rows}))\n" ++
  "        return Rejection(f\"{actor.value} may not {event.value} a case in state {state.value}; only {allowed}\", rows[0].legal_source)\n" ++
  "    return Rejection(f\"{event.value} is not allowed in state {state.value}\", None)\n\n\n" ++
  "def transition(\n    state: State, event: Event, actor: Actor, facts: frozenset[str] = frozenset()\n) -> State | Rejection:\n" ++
  "    \"\"\"The state `step` leads to, or its rejection.\"\"\"\n" ++
  "    result = step(state, event, actor, facts)\n" ++
  "    return result if isinstance(result, Rejection) else result.target\n"


/-! ## The legal clock (HIF-18, ADR-0031): `Seia.Calendar`, mirrored -/

def holidayRow (h : Holiday) : String :=
  s!"    Holiday(date({h.year}, {h.month}, {h.dayOfMonth}), {pyStr h.name}, {pyStr h.legalSource}, " ++
  s!"{pyStr h.unverified}),"

def clockBody : String :=
  "\n\n" ++
  s!"LAW_BEFORE_21850: str = {pyStr lawBefore21850}\n" ++
  "\"\"\"The fact for an act before Ley 21.850 came into force (ADR-0033).\"\"\"\n\n" ++
  s!"LAW_FROM_21850: str = {pyStr lawFrom21850}\n" ++
  "\"\"\"The fact for an act from the day Ley 21.850 came into force (ADR-0033).\"\"\"\n\n" ++
  s!"LAW_21850_IN_FORCE: date = date({law21850InForce.1}, {law21850InForce.2.1}, {law21850InForce.2.2})\n" ++
  "\"\"\"The day Ley 21.850 came into force (`Seia.law21850InForce`).\"\"\"\n\n\n" ++
  "def regime_fact(day: date) -> str:\n" ++
  "    \"\"\"The regime fact for an act on `day`: the law in force that day (ADR-0033).\"\"\"\n" ++
  "    return LAW_FROM_21850 if day >= LAW_21850_IN_FORCE else LAW_BEFORE_21850\n\n\n" ++
  s!"CALENDAR_START: date = date({calendarFirstYear}, 1, 1)\n" ++
  r#""""The first day the holiday calendar covers (`Seia.calendarStart`)."""

"# ++ s!"CALENDAR_END: date = date({calendarLastYear}, 12, 31)\n" ++
  r#""""The last day the holiday calendar covers; días hábiles after it are not known."""

HABIL_SEARCH: int = "# ++ toString habilSearch ++ r#"
"""How many days `next_dia_habil` looks ahead (`Seia.habilSearch`)."""


@dataclass(frozen=True)
class Holiday:
    """A national holiday, the law that makes it one, and why it is not verified ("" if it is)."""

    day: date
    name: str
    legal_source: str
    unverified: str


HOLIDAYS: tuple[Holiday, ...] = (
"# ++ "\n".intercalate (holidays.map holidayRow) ++ r#"
)
"""The national holidays of 2021-2027, as `Seia.holidays` (sources: corpus `seia/holidays.md`)."""

_HOLIDAY_DAYS: frozenset[date] = frozenset(h.day for h in HOLIDAYS)


class CalendarRangeError(ValueError):
    """A date outside the holiday calendar, whose días hábiles are not known."""


def _check_in_calendar(day: date) -> None:
    if not CALENDAR_START <= day <= CALENDAR_END:
        raise CalendarRangeError(
            f"{day.isoformat()} is outside the holiday calendar "
            f"({CALENDAR_START.isoformat()} to {CALENDAR_END.isoformat()})"
        )


_SATURDAY: int = 5
"""`date.weekday()` of Saturday; Monday is 0, as `Seia.weekday`."""


def _is_habil(day: date) -> bool:
    return day.weekday() < _SATURDAY and day not in _HOLIDAY_DAYS


def is_dia_habil(day: date) -> bool:
    """Monday to Friday and not a holiday (RSEIA art. 23), as `Seia.isHabil`."""
    _check_in_calendar(day)
    return _is_habil(day)


def next_dia_habil(day: date) -> date:
    """The first día hábil after `day`, as `Seia.nextHabil`."""
    candidate = day + timedelta(days=1)
    for _ in range(HABIL_SEARCH):
        if _is_habil(candidate):
            break
        candidate += timedelta(days=1)
    _check_in_calendar(candidate)
    return candidate


def add_dias_habiles(start: date, n: int) -> date:
    """The last day of a plazo of `n` días hábiles notified on `start`, as `Seia.addDiasHabiles`.

    Counted from the day after notification (Ley 19.300 art. 88; RSEIA art. 23). Raises
    `CalendarRangeError` when `start` or the result is outside the calendar.
    """
    if n < 0:
        raise ValueError("a plazo cannot have a negative number of días")
    _check_in_calendar(start)
    day = start
    for _ in range(n):
        day = next_dia_habil(day)
    return day


def dias_habiles_between(start: date, end: date) -> int:
    """The días hábiles after `start` up to and including `end`, as `Seia.diasHabilesBetween`."""
    _check_in_calendar(start)
    _check_in_calendar(end)
    count = 0
    day = start + timedelta(days=1)
    while day <= end:
        count += _is_habil(day)
        day += timedelta(days=1)
    return count


@dataclass(frozen=True)
class ClockRunning:
    """The clock runs, counting días hábiles from the day after `since`."""

    since: date


@dataclass(frozen=True)
class ClockStopped:
    """The clock stopped on `since` because the case entered `reason` (one of `CLOCK_STOPPED`)."""

    since: date
    reason: State


@dataclass(frozen=True)
class Clock:
    """A case's legal clock, as `Seia.Clock`: días hábiles counted before `status` began."""

    elapsed: int
    status: ClockRunning | ClockStopped

    @classmethod
    def start(cls, day: date) -> "Clock":
        """A clock that starts running on `day` (notification), with nothing elapsed."""
        return cls(0, ClockRunning(day))

    def elapsed_at(self, today: date) -> int:
        """The días hábiles elapsed by the end of `today`; a stopped clock does not advance."""
        if isinstance(self.status, ClockRunning):
            return self.elapsed + dias_habiles_between(self.status.since, today)
        return self.elapsed

    def stop(self, day: date, reason: State) -> "Clock | None":
        """Stop a running clock on `day` (that day counts).

        None if it is stopped, `reason` does not stop it, or `day` is before it started running.
        """
        if reason not in CLOCK_STOPPED or not isinstance(self.status, ClockRunning):
            return None
        if day < self.status.since:
            return None
        return Clock(self.elapsed + dias_habiles_between(self.status.since, day), ClockStopped(day, reason))

    def resume(self, day: date) -> "Clock | None":
        """Resume a stopped clock on `day`, counting from the day after.

        None if it runs, or if `day` is before the day it stopped (stopped days would count twice).
        """
        if isinstance(self.status, ClockStopped) and self.status.since <= day:
            return Clock(self.elapsed, ClockRunning(day))
        return None

    def deadline(self, total: int) -> date | None:
        """The last day of a plazo of `total` días hábiles; None while the clock is stopped."""
        if isinstance(self.status, ClockRunning):
            return add_dias_habiles(self.status.since, max(total - self.elapsed, 0))
        return None
"#

def main : IO Unit := IO.print (body ++ clockBody)
