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
  | titular   -- the proponent
  | sea       -- SEA: Director Regional or Ejecutivo, Comisión de Evaluación
  | sma       -- Superintendencia del Medio Ambiente
  | oaeca     -- agencies with environmental competence, GORE, municipalities
  | citizen   -- citizens and organisations
  deriving DecidableEq, Repr, Inhabited

/-- Where a case is. Phases follow process-map.md. -/
inductive State where
  -- phase 0: before filing
  | idea | pertinenciaRequested | notRequired | outsideSeia | toBeFiled
  -- phase 1: filing and admission
  | filed | inadmissible
  -- phase 2: evaluation
  | admitted | awaitingAdenda | adendaReview
  | earlyTerminated | reposicionPending | returned | withdrawn
  -- boundary with phase 3
  | iceIssued
  deriving DecidableEq, Repr, Inhabited

/-- What happens to a case. -/
inductive Event where
  -- phase 0
  | requestPertinencia | pertinenciaMustEnter | pertinenciaNeedNotEnter
  | assessListed | assessNotListed | enterVoluntarily | stayOutside | smaRequiresEntry
  | fileDia | fileEia
  -- phase 1
  | admit | declareInadmissible | publishExtract | publishDiaList
  -- phase 2
  | agencyReport | notifySmaOfPas
  | requestPac | openPac | closePac | openPcpi | closePcpi | holdIndigenousMeetings
  | issueIcsara | fileAdenda | adendaLapsed
  | terminateEarly | fileReposicion | upholdReposicion | rejectReposicion
  | withdraw | issueIce
  deriving DecidableEq, Repr, Inhabited

def Actor.all : List Actor := [.titular, .sea, .sma, .oaeca, .citizen]

def State.all : List State :=
  [.idea, .pertinenciaRequested, .notRequired, .outsideSeia, .toBeFiled,
   .filed, .inadmissible,
   .admitted, .awaitingAdenda, .adendaReview,
   .earlyTerminated, .reposicionPending, .returned, .withdrawn,
   .iceIssued]

def Event.all : List Event :=
  [.requestPertinencia, .pertinenciaMustEnter, .pertinenciaNeedNotEnter,
   .assessListed, .assessNotListed, .enterVoluntarily, .stayOutside, .smaRequiresEntry,
   .fileDia, .fileEia,
   .admit, .declareInadmissible, .publishExtract, .publishDiaList,
   .agencyReport, .notifySmaOfPas,
   .requestPac, .openPac, .closePac, .openPcpi, .closePcpi, .holdIndigenousMeetings,
   .issueIcsara, .fileAdenda, .adendaLapsed,
   .terminateEarly, .fileReposicion, .upholdReposicion, .rejectReposicion,
   .withdraw, .issueIce]

/-- The Python enum value (snake case); the member name is its upper case. -/
def Actor.py : Actor → String
  | .titular => "titular" | .sea => "sea" | .sma => "sma" | .oaeca => "oaeca"
  | .citizen => "citizen"

def State.py : State → String
  | .idea => "idea" | .pertinenciaRequested => "pertinencia_requested"
  | .notRequired => "not_required" | .outsideSeia => "outside_seia"
  | .toBeFiled => "to_be_filed" | .filed => "filed" | .inadmissible => "inadmissible"
  | .admitted => "admitted" | .awaitingAdenda => "awaiting_adenda"
  | .adendaReview => "adenda_review" | .earlyTerminated => "early_terminated"
  | .reposicionPending => "reposicion_pending" | .returned => "returned"
  | .withdrawn => "withdrawn" | .iceIssued => "ice_issued"

def Event.py : Event → String
  | .requestPertinencia => "request_pertinencia"
  | .pertinenciaMustEnter => "pertinencia_must_enter"
  | .pertinenciaNeedNotEnter => "pertinencia_need_not_enter"
  | .assessListed => "assess_listed" | .assessNotListed => "assess_not_listed"
  | .enterVoluntarily => "enter_voluntarily" | .stayOutside => "stay_outside"
  | .smaRequiresEntry => "sma_requires_entry"
  | .fileDia => "file_dia" | .fileEia => "file_eia"
  | .admit => "admit" | .declareInadmissible => "declare_inadmissible"
  | .publishExtract => "publish_extract" | .publishDiaList => "publish_dia_list"
  | .agencyReport => "agency_report" | .notifySmaOfPas => "notify_sma_of_pas"
  | .requestPac => "request_pac" | .openPac => "open_pac" | .closePac => "close_pac"
  | .openPcpi => "open_pcpi" | .closePcpi => "close_pcpi"
  | .holdIndigenousMeetings => "hold_indigenous_meetings"
  | .issueIcsara => "issue_icsara" | .fileAdenda => "file_adenda"
  | .adendaLapsed => "adenda_lapsed"
  | .terminateEarly => "terminate_early" | .fileReposicion => "file_reposicion"
  | .upholdReposicion => "uphold_reposicion" | .rejectReposicion => "reject_reposicion"
  | .withdraw => "withdraw" | .issueIce => "issue_ice"

/-- A dead end: no event moves the case on. -/
def State.terminal : State → Bool
  | .inadmissible | .returned | .withdrawn => true
  | _ => false

/-- The phase a state belongs to (process-map.md); a boundary state belongs to the next one. -/
def State.phase : State → Nat
  | .idea | .pertinenciaRequested | .notRequired | .outsideSeia | .toBeFiled => 0
  | .filed | .inadmissible => 1
  | .iceIssued => 3
  | _ => 2

/-- The legal clock is stopped (RSEIA arts. 92, 96; Ley arts. 15, 18). -/
def State.clockStopped : State → Bool
  | .awaitingAdenda => true
  | _ => false

theorem Actor.all_complete (a : Actor) : a ∈ Actor.all := by cases a <;> decide
theorem State.all_complete (s : State) : s ∈ State.all := by cases s <;> decide
theorem Event.all_complete (e : Event) : e ∈ Event.all := by cases e <;> decide

end Seia
