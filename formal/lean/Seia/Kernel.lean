import Seia.Vocab

/-!
# The transition table's shape and the step function (ADR-0016)

A rule is one row: from `source`, `actor` fires `event` and the case moves to `target`.
`guard` names a precondition the service checks on the case's data (none in the spike).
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
  guard : Option String := none
  inferred : Bool := false
  deriving Repr

/-- The same event and actor, staying in each of `states` (activity that does not move the case). -/
def stays (states : List State) (e : Event) (a : Actor) (src : String)
    (guard : Option String := none) : List Transition :=
  states.map fun s => { source := s, event := e, actor := a, target := s, legalSource := src, guard := guard }

/-- The rows that match a state and an event, whoever fires it. -/
def rowsFor (table : List Transition) (s : State) (e : Event) : List Transition :=
  table.filter fun t => t.source == s && t.event == e

/-- One step: the first row matching state, event and actor. The generated Python mirrors it. -/
def step (table : List Transition) (s : State) (e : Event) (a : Actor) : Option State :=
  (table.find? fun t => t.source == s && t.event == e && t.actor == a).map (·.target)

/-- A step only ever follows a row of the table. -/
theorem step_follows_a_row (table : List Transition) (s : State) (e : Event) (a : Actor)
    (s' : State) (h : step table s e a = some s') :
    ∃ t ∈ table, t.source = s ∧ t.event = e ∧ t.actor = a ∧ t.target = s' := by
  unfold step at h
  simp only [Option.map_eq_some_iff] at h
  obtain ⟨t, hf, rfl⟩ := h
  have hmem := List.mem_of_find?_eq_some hf
  have hp : (t.source == s && t.event == e && t.actor == a) = true :=
    List.find?_some (p := fun (x : Transition) => x.source == s && x.event == e && x.actor == a) hf
  rw [Bool.and_eq_true, Bool.and_eq_true] at hp
  exact ⟨t, hmem, eq_of_beq hp.1.1, eq_of_beq hp.1.2, eq_of_beq hp.2, rfl⟩

end Seia
