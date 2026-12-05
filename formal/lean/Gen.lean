import Seia

/-!
# Python generator (ADR-0016)

Prints the body of `app/services/seia_fsm_gen.py` from the Lean table. `scripts/gen_fsm.py`
adds the header with the Lean sources' hash and formats the result.
-/
open Seia

def pyStr (s : String) : String :=
  "\"" ++ (s.replace "\\" "\\\\" |>.replace "\"" "\\\"" |>.replace "\n" "\\n") ++ "\""

def enumClass (name doc : String) (members : List String) : String :=
  let lines := members.map fun m => s!"    {m.toUpper} = {pyStr m}"
  s!"class {name}(StrEnum):\n    \"\"\"{doc}\"\"\"\n\n" ++ "\n".intercalate lines ++ "\n"

def pyOpt : Option String → String
  | none => "None"
  | some g => pyStr g

def row (t : Transition) : String :=
  s!"    Transition(State.{t.source.py.toUpper}, Event.{t.event.py.toUpper}, Actor.{t.actor.py.toUpper}, " ++
  s!"State.{t.target.py.toUpper}, {pyStr t.legalSource}, {pyOpt t.guard}, {if t.inferred then "True" else "False"}),"

def body : String :=
  "\"\"\"The SEIA workflow kernel, generated from the Lean transition table (ADR-0016).\"\"\"\n\n" ++
  "from dataclasses import dataclass\nfrom enum import StrEnum\n\n\n" ++
  enumClass "Actor" "Who can fire an event." (Actor.all.map Actor.py) ++ "\n\n" ++
  enumClass "State" "Where a case is." (State.all.map State.py) ++ "\n\n" ++
  enumClass "Event" "What happens to a case." (Event.all.map Event.py) ++ "\n\n" ++
  "@dataclass(frozen=True)\nclass Transition:\n    \"\"\"One row: from source, actor fires event and the case moves to target.\"\"\"\n\n" ++
  "    source: State\n    event: Event\n    actor: Actor\n    target: State\n    legal_source: str\n" ++
  "    guard: str | None\n    inferred: bool\n\n\n" ++
  "@dataclass(frozen=True)\nclass Rejection:\n    \"\"\"Why a step is not allowed, and the rule that says so (None: no rule has this event here).\"\"\"\n\n" ++
  "    reason: str\n    legal_source: str | None\n\n\n" ++
  "TERMINAL: frozenset[State] = frozenset({" ++ ", ".intercalate ((State.all.filter (·.terminal)).map fun st => s!"State.{st.py.toUpper}") ++ "})\n" ++
  "\"\"\"Dead ends: no event moves the case on.\"\"\"\n\n" ++
  "CLOCK_STOPPED: frozenset[State] = frozenset({" ++ ", ".intercalate ((State.all.filter (·.clockStopped)).map fun st => s!"State.{st.py.toUpper}") ++ "})\n" ++
  "\"\"\"States in which the legal clock does not run.\"\"\"\n\n" ++
  "TABLE: tuple[Transition, ...] = (\n" ++ "\n".intercalate (table.map row) ++ "\n)\n\n\n" ++
  "def transition(state: State, event: Event, actor: Actor) -> State | Rejection:\n" ++
  "    \"\"\"One step, as `Seia.step` in Lean: the first row matching state, event and actor.\"\"\"\n" ++
  "    rows = [t for t in TABLE if t.source is state and t.event is event]\n" ++
  "    for t in rows:\n        if t.actor is actor:\n            return t.target\n" ++
  "    if rows:\n" ++
  "        allowed = \", \".join(sorted({t.actor.value for t in rows}))\n" ++
  "        return Rejection(f\"{actor.value} may not {event.value} a case in state {state.value}; only {allowed}\", rows[0].legal_source)\n" ++
  "    return Rejection(f\"{event.value} is not allowed in state {state.value}\", None)\n"

def main : IO Unit := IO.print body
