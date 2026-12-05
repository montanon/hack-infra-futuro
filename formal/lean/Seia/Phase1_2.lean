import Seia.Kernel

/-!
# Phases 1-2: filing, admission and evaluation (process-map.md)

Guards name case facts the service checks before a step: `is_dia`, `is_eia`,
`within_early_termination_window`, `icsara_rounds_left`, `participation_closed`,
`indigenous_directly_affected`, `indigenous_land_nearby`, `pac_requested`.
-/
namespace Seia

/-- States in which the evaluation is open (the agency reports and participation go on). -/
def evaluating : List State := [.admitted, .awaitingAdenda, .adendaReview]

def phase1_2 : List Transition := [
  -- phase 1: admission (RSEIA art. 31; urgency is decided with it, RSEIA art. 67)
  { source := .filed, event := .admit, actor := .sea, target := .admitted,
    legalSource := "RSEIA art. 31" },
  { source := .filed, event := .declareInadmissible, actor := .sea, target := .inadmissible,
    legalSource := "RSEIA art. 31" },
  -- evaluation: ICSARA and Adenda (clock stopped while the Adenda is awaited)
  { source := .admitted, event := .issueIcsara, actor := .sea, target := .awaitingAdenda,
    legalSource := "Ley 19.300 arts. 16, 18; RSEIA arts. 38, 50" },
  { source := .adendaReview, event := .issueIcsara, actor := .sea, target := .awaitingAdenda,
    legalSource := "RSEIA arts. 42, 43, 52", guard := some "icsara_rounds_left" },
  { source := .awaitingAdenda, event := .fileAdenda, actor := .titular, target := .adendaReview,
    legalSource := "Ley 19.300 arts. 16, 18; RSEIA arts. 39, 51" },
  { source := .awaitingAdenda, event := .adendaLapsed, actor := .sea, target := .iceIssued,
    legalSource := "RSEIA arts. 40, 52" },
  { source := .admitted, event := .issueIce, actor := .sea, target := .iceIssued,
    legalSource := "RSEIA arts. 44, 56", guard := some "participation_closed" },
  { source := .adendaReview, event := .issueIce, actor := .sea, target := .iceIssued,
    legalSource := "RSEIA arts. 44, 56", guard := some "participation_closed" },
  -- early termination, counted from admission, and reposición
  { source := .admitted, event := .terminateEarly, actor := .sea, target := .earlyTerminated,
    legalSource := "Ley 19.300 arts. 15 bis, 18 bis; RSEIA arts. 36, 48",
    guard := some "within_early_termination_window" },
  { source := .earlyTerminated, event := .fileReposicion, actor := .titular,
    target := .reposicionPending, legalSource := "Ley 19.300 arts. 15 bis, 18 bis" },
  { source := .reposicionPending, event := .upholdReposicion, actor := .sea, target := .admitted,
    legalSource := "Ley 19.300 arts. 15 bis, 18 bis" },
  { source := .reposicionPending, event := .rejectReposicion, actor := .sea, target := .returned,
    legalSource := "Ley 19.300 arts. 15 bis, 18 bis" },
  -- withdrawal
  { source := .filed, event := .withdraw, actor := .titular, target := .withdrawn,
    legalSource := "Ley 19.880 art. 42" },
  { source := .earlyTerminated, event := .withdraw, actor := .titular, target := .withdrawn,
    legalSource := "Ley 19.880 art. 42" }
] ++
  stays [.admitted] .publishExtract .titular "Ley 19.300 art. 28; RSEIA art. 87" (some "is_eia") ++
  stays [.admitted] .publishDiaList .sea "Ley 19.300 arts. 30, 30 ter" (some "is_dia") ++
  ((stays evaluating .withdraw .titular "Ley 19.880 art. 42").map fun t => { t with target := .withdrawn }) ++
  stays [.admitted, .adendaReview] .agencyReport .oaeca "Ley 19.300 arts. 8, 9 ter; RSEIA art. 107" ++
  stays [.admitted, .adendaReview] .notifySmaOfPas .oaeca "RSEIA art. 109; Ley 19.300 art. 24" ++
  stays [.admitted] .requestPac .citizen "Ley 19.300 art. 30 bis; RSEIA art. 94" (some "is_dia") ++
  stays [.admitted, .adendaReview] .openPac .sea "Ley 19.300 arts. 29, 30 bis; RSEIA arts. 92, 96" ++
  stays evaluating .closePac .sea "Ley 19.300 arts. 29, 30 bis" ++
  stays [.admitted, .adendaReview] .openPcpi .sea "RSEIA arts. 85, 92" (some "indigenous_directly_affected") ++
  stays evaluating .closePcpi .sea "RSEIA arts. 85, 92" ++
  stays [.admitted] .holdIndigenousMeetings .sea "RSEIA art. 86" (some "indigenous_land_nearby")

end Seia
