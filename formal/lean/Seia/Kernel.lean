import Seia.Vocab

/-!
# The transition table's shape and the step function (ADR-0018)

A rule is one row: from `source`, `actor` fires `event` and the case moves to `target`.
`guards` name case facts that must all hold (`is_eia`, `participation_closed`, ...). The app
computes the facts from the case and passes them to `step`; a row whose guards are not all
among the facts does not apply. The kernel enforces them; it does not compute them.
`legalSource` cites the article; `inferred` marks a row resting on a fact the corpus marks
inferred, which no proof may depend on. `sets` and `clears` are the facts the step itself
establishes or ends (closing the PAC sets `participation_closed`); the app stores the case's
facts after each step as `factsAfter` gives them (HIF-168).
-/
namespace Seia

structure Transition where
  source : State
  event : Event
  actor : Actor
  target : State
  legalSource : String
  guards : List String := []
  inferred : Bool := false
  sets : List String := []
  clears : List String := []
  deriving Repr

/-- The case's facts after this row's step: its `clears` removed, its `sets` added. -/
def Transition.factsAfter (t : Transition) (facts : List String) : List String :=
  ((facts.filter fun f => !t.clears.contains f) ++ t.sets).eraseDups

/-- The same rows, each also setting `sets` and clearing `clears`. -/
def withEffects (sets clears : List String) (rows : List Transition) : List Transition :=
  rows.map fun t => { t with sets, clears }

/-- The same event and actor, staying in each of `states` (activity that does not move the case). -/
def stays (states : List State) (e : Event) (a : Actor) (src : String)
    (guards : List String := []) (inferred := false) : List Transition :=
  states.map fun s =>
    { source := s, event := e, actor := a, target := s, legalSource := src, guards, inferred }

/-- The rows that match a state and an event, whoever fires it. -/
def rowsFor (table : List Transition) (s : State) (e : Event) : List Transition :=
  table.filter fun t => t.source == s && t.event == e

/-- The row's guards all hold among the case's facts. -/
def Transition.holds (t : Transition) (facts : List String) : Bool := t.guards.all facts.contains

/-- One step: the first row matching state, event and actor whose guards hold. The generated
Python mirrors it. -/
def step (table : List Transition) (s : State) (e : Event) (a : Actor) (facts : List String := []) :
    Option State :=
  (table.find? fun t => t.source == s && t.event == e && t.actor == a && t.holds facts).map (·.target)

/-- A step only ever follows a row of the table. -/
theorem step_follows_a_row (table : List Transition) (s : State) (e : Event) (a : Actor)
    (facts : List String) (s' : State) (h : step table s e a facts = some s') :
    ∃ t ∈ table, t.source = s ∧ t.event = e ∧ t.actor = a ∧ t.target = s' ∧ t.holds facts = true := by
  unfold step at h
  simp only [Option.map_eq_some_iff] at h
  obtain ⟨t, hf, rfl⟩ := h
  have hmem := List.mem_of_find?_eq_some hf
  have hp : (t.source == s && t.event == e && t.actor == a && t.holds facts) = true :=
    List.find?_some
      (p := fun (x : Transition) => x.source == s && x.event == e && x.actor == a && x.holds facts) hf
  rw [Bool.and_eq_true, Bool.and_eq_true, Bool.and_eq_true] at hp
  exact ⟨t, hmem, eq_of_beq hp.1.1.1, eq_of_beq hp.1.1.2, eq_of_beq hp.1.2, rfl, hp.2⟩

/-- States reachable from `start` in at most `fuel` steps, ignoring guards (an upper bound). -/
def reach (table : List Transition) : Nat → List State → List State
  | 0, seen => seen
  | n + 1, seen =>
    let next := table.filter (fun t => seen.contains t.source) |>.map (·.target)
    reach table n (seen ++ next.filter (fun s => !seen.contains s)).eraseDups

end Seia
