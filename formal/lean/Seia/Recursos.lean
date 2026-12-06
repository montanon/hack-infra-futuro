import Seia.Kernel

/-!
# Recursos under Ley 19.880 against any SEIA act: invalidación (art. 53) and reposición (art. 59)

Neither suspends the act (Ley 19.880 art. 57), so in this model neither moves the case: each is
activity on the case's current state. A recurso that is upheld and changes the act is not
modelled; the replay reports it as such.

Early termination has its own reposición, which does move the case (`Phase1_2`: `earlyTerminated`
→ `reposicionPending`). Those two states are left out here, so a key never has two rows.

The regime (ADR-0033). Invalidación exists under both regimes. Its term was two years before
Ley 21.850 and is one year since; the caller computes `within_invalidacion_period` for the act's
regime, so the row is shared. The claim against an invalidación decision on an RCA before the
Tribunal Ambiental (Ley 20.600 art. 17 N° 8) exists only before Ley 21.850. Whether it covered an
RCA is `unverified` in the corpus, so that row is `inferred`.

Facts the app passes: `within_invalidacion_period` (Ley 19.880 art. 53), `within_reposicion_period`
(5 días, art. 59), `actor_has_standing` (art. 21), `actor_requested_invalidacion` (Ley 20.600
art. 18 N° 7), `within_court_period` (30 días, art. 17 N° 8), and the regime fact. Derived from the
history, never passed: `invalidacion_pending` and `reposicion_pending` (a recurso not yet decided).
-/
namespace Seia

/-- The states a recurso under Ley 19.880 may be brought in: any open state from admission on, the
first act of the SEA on the project, except the early termination's own reposición. Before
admission there is no act of the evaluation to challenge. -/
def recursoStates : List State :=
  State.all.filter fun s =>
    s.phase ≥ 2 && !s.terminal && s != .earlyTerminated && s != .reposicionPending

/-- The recurso states in which the project has an RCA: the claim to the Tribunal against an
invalidación decision is against an RCA (Ley 20.600 art. 17 N° 8; HIF-174). -/
def rcaStates : List State :=
  recursoStates.filter fun s => s.phase ≥ 4 || s == .rcaFavourable || s == .rcaUnfavourable

/-- The proponent, and a third party with standing, in `states`. -/
def parties (e : Event) (src : String) (guards : List String) (inferred := false)
    (states := recursoStates) : List Transition :=
  stays states e .titular src guards inferred ++
  stays states e .citizen src (guards ++ ["actor_has_standing"]) inferred

def recursos : List Transition :=
  -- invalidación: requested by a party, opened and heard, decided by the SEA
  parties .requestInvalidacion "Ley 19.880 art. 53" ["within_invalidacion_period"] ++
  -- HIF-168 (rehearsal 4): the SEA opens or decides an invalidación only while one is pending
  -- (`invalidacion_pending`, derived from the case's history: more requested than decided).
  stays recursoStates .openInvalidacion .sea "Ley 19.880 art. 53" ["invalidacion_pending"] ++
  stays recursoStates .rejectInvalidacion .sea "Ley 19.880 art. 53" ["invalidacion_pending"] ++
  -- before Ley 21.850 only: the claim to the Tribunal Ambiental against that decision (the
  -- `law_before_21850` guard carries the regime; the source is the citation only)
  parties .sueOnInvalidacion "Ley 20.600 arts. 17 N° 8, 18 N° 7"
    ["law_before_21850", "actor_requested_invalidacion", "within_court_period"] (inferred := true)
    (states := rcaStates) ++
  -- reposición: filed within 5 días, decided within 30 by the body that issued the act
  parties .fileReposicion "Ley 19.880 art. 59" ["within_reposicion_period"] ++
  -- likewise a reposición: decided only while one is pending (`reposicion_pending`, derived)
  stays recursoStates .rejectReposicion .sea "Ley 19.880 art. 59" ["reposicion_pending"]

end Seia
