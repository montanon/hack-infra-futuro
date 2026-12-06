import Seia.Vocab

/-!
# The transition table's shape and the step function (ADR-0018)

A rule is one row: from `source`, `actor` fires `event` and the case moves to `target`.
`guards` name case facts that must all hold (`is_eia`, `participation_closed`, ...). The app
computes the facts from the case and passes them to `step`; a row whose guards are not all
among the facts does not apply. The kernel enforces them; it does not compute them.
`legalSource` cites the article; `inferred` marks a row resting on a fact the corpus marks
inferred, which no proof may depend on.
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
  deriving Repr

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

/-- The two regime facts (ADR-0033): the law before Ley 21.850, and from it (2026-11-01). -/
def lawBefore21850 : String := "law_before_21850"
def lawFrom21850 : String := "law_from_21850"

/-- The day Ley 21.850 came into force (corpus `seia/reforms.md`): year, month, day. -/
def law21850InForce : Nat × Nat × Nat := (2026, 11, 1)

/-- Facts that name both regimes: no act is under both laws, so no step is taken on them. -/
def regimeConflict (facts : List String) : Bool :=
  facts.contains lawBefore21850 && facts.contains lawFrom21850

/-- One step: the first row matching state, event and actor whose guards hold, unless the facts
name both regimes (ADR-0033). The generated Python mirrors it. -/
def step (table : List Transition) (s : State) (e : Event) (a : Actor) (facts : List String := []) :
    Option State :=
  if regimeConflict facts then none else
  (table.find? fun t => t.source == s && t.event == e && t.actor == a && t.holds facts).map (·.target)

/-- No step is taken on facts that name both regimes (ADR-0033). -/
theorem step_needs_one_regime (table : List Transition) (s : State) (e : Event) (a : Actor)
    (facts : List String) (h : regimeConflict facts = true) : step table s e a facts = none := by
  simp [step, h]

/-- A step only ever follows a row of the table. -/
theorem step_follows_a_row (table : List Transition) (s : State) (e : Event) (a : Actor)
    (facts : List String) (s' : State) (h : step table s e a facts = some s') :
    ∃ t ∈ table, t.source = s ∧ t.event = e ∧ t.actor = a ∧ t.target = s' ∧ t.holds facts = true := by
  unfold step at h
  split at h
  · exact absurd h (by simp)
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
