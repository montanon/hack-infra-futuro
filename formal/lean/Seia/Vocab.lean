/-!
# SEIA kernel vocabulary (ADR-0016)

The states, events and actors of the whole SEIA. Shared by every phase module: add
constructors here, keep each list in `all` complete (the theorems below check it), and give
each a Python name. Rules live in the phase modules, never here. Parallel phase work: one
owner (the swarm planner, or the first PR) adds the constructors every phase needs, before
the phase modules are written, so the phase PRs do not conflict here.
-/
namespace Seia

/-- Who can fire an event. -/
inductive Actor where
  | titular
  | sea
  deriving DecidableEq, Repr, Inhabited

/-- Where a case is. -/
inductive State where
  | filed
  | admitted
  deriving DecidableEq, Repr, Inhabited

/-- What happens to a case. -/
inductive Event where
  | admit
  deriving DecidableEq, Repr, Inhabited

def Actor.all : List Actor := [.titular, .sea]
def State.all : List State := [.filed, .admitted]
def Event.all : List Event := [.admit]

/-- The Python enum member name and value. -/
def Actor.py : Actor → String
  | .titular => "titular"
  | .sea => "sea"

def State.py : State → String
  | .filed => "filed"
  | .admitted => "admitted"

def Event.py : Event → String
  | .admit => "admit"

theorem Actor.all_complete (a : Actor) : a ∈ Actor.all := by cases a <;> decide
theorem State.all_complete (s : State) : s ∈ State.all := by cases s <;> decide
theorem Event.all_complete (e : Event) : e ∈ Event.all := by cases e <;> decide

end Seia
