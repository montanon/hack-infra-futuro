import Seia.Kernel

/-!
# Phases 1-2: filing, admission and evaluation (process-map.md)

Facts the app passes for the guards: `is_dia`, `is_eia`, `pac_due` (EIA always; DIA once
requested and ordered, Ley art. 30 bis), `indigenous_directly_affected`,
`indigenous_land_nearby`, `within_early_termination_window` (E 40 / D 30 días from admission),
`icsara_rounds_left` (ordinary: ICSARA + complementario; EIA one more if justified; 25
septies: D one, E two), `adenda_substantive`, `adenda_deadline_lapsed`, `participation_closed`, `pac_open` (the PAC window is open), `pac_unopened` (no PAC opening or closing step yet), `pcpi_open` (the PCPI window is open; all four derived from the history), `pac_period_lapsed` (a DIA's 20 días of PAC have run out),
`reposicion_period_lapsed`, `new_round_due` (EIA; DIA only if it had PAC, RSEIA arts. 92, 96),
`pas_requested` (the filing includes a PAS, RSEIA art. 107). Days are the legal clock's (HIF-18).
`is_dia` and `is_eia` must come from the filing event in the case's log, not from the caller.
-/
namespace Seia

/-- States in which the evaluation is open. -/
def evaluating : List State := [.admitted, .awaitingAdenda, .adendaReview, .newParticipationRound]

/-- States from which the proponent can still withdraw (Ley 19.880 art. 42). -/
def withdrawable : List State :=
  [.filed, .earlyTerminated, .reposicionPending] ++ evaluating

def phase1_2 : List Transition := [
  -- phase 1: admission (RSEIA art. 31)
  { source := .filed, event := .admit, actor := .sea, target := .admitted,
    legalSource := "RSEIA art. 31" },
  { source := .filed, event := .declareInadmissible, actor := .sea, target := .inadmissible,
    legalSource := "RSEIA art. 31" },
  -- ICSARA and Adenda: the clock stops while the Adenda is awaited
  { source := .admitted, event := .issueIcsara, actor := .sea, target := .awaitingAdenda,
    legalSource := "RSEIA arts. 38, 50" },
  { source := .adendaReview, event := .issueIcsara, actor := .sea, target := .awaitingAdenda,
    legalSource := "RSEIA arts. 41, 43, 53", guards := ["icsara_rounds_left"] },
  { source := .awaitingAdenda, event := .fileAdenda, actor := .titular, target := .adendaReview,
    legalSource := "RSEIA arts. 38, 41, 50, 53" },
  { source := .awaitingAdenda, event := .adendaLapsed, actor := .sea, target := .iceIssued,
    legalSource := "RSEIA arts. 37, 41, 43, 53-55",
    guards := ["adenda_deadline_lapsed", "participation_closed"] },
  -- a substantive Adenda reopens participation, with the clock stopped
  { source := .adendaReview, event := .openNewParticipationRound, actor := .sea,
    target := .newParticipationRound, legalSource := "Ley 19.300 arts. 29, 30 bis; RSEIA arts. 92, 96",
    guards := ["adenda_substantive", "new_round_due"] },
  { source := .newParticipationRound, event := .closeNewParticipationRound, actor := .sea,
    target := .adendaReview, legalSource := "RSEIA arts. 92, 96" },
  -- the ICE (phase 3 continues from it)
  { source := .admitted, event := .issueIce, actor := .sea, target := .iceIssued,
    legalSource := "RSEIA arts. 44, 56", guards := ["participation_closed"] },
  { source := .adendaReview, event := .issueIce, actor := .sea, target := .iceIssued,
    legalSource := "RSEIA arts. 44, 56", guards := ["participation_closed"] },
  -- early termination, counted from admission, and reposición
  { source := .admitted, event := .terminateEarly, actor := .sea, target := .earlyTerminated,
    legalSource := "Ley 19.300 arts. 15 bis, 18 bis; RSEIA arts. 36, 48",
    guards := ["within_early_termination_window"] },
  { source := .earlyTerminated, event := .fileReposicion, actor := .titular,
    target := .reposicionPending, legalSource := "Ley 19.300 arts. 15 bis, 18 bis" },
  -- The corpus gives the reposición period, not who records that the termination is firm.
  { source := .earlyTerminated, event := .terminationFirm, actor := .sea, target := .returned,
    legalSource := "Ley 19.300 arts. 15 bis, 18 bis", guards := ["reposicion_period_lapsed"],
    inferred := true },
  { source := .reposicionPending, event := .upholdReposicion, actor := .sea, target := .admitted,
    legalSource := "Ley 19.300 arts. 15 bis, 18 bis" },
  { source := .reposicionPending, event := .rejectReposicion, actor := .sea, target := .returned,
    legalSource := "Ley 19.300 arts. 15 bis, 18 bis" }
] ++
  (withdrawable.map fun s =>
    { source := s, event := .withdraw, actor := .titular, target := .withdrawn,
      legalSource := "Ley 19.880 art. 42" }) ++
  -- filing options, declared with the filing
  stays [.filed] .requestUrgency .titular "RSEIA art. 67" ["is_eia"] ++
  stays [.filed] .declareSpecialRegime .titular "Ley 19.300 art. 25 septies" ++
  -- publicity, counted from admission
  stays evaluating .publishExtract .titular "Ley 19.300 art. 28; RSEIA arts. 32, 88" ["is_eia"] ++
  -- The corpus says DIAs are listed monthly in the Diario Oficial but not who lists them.
  stays evaluating .publishDiaList .sea "Ley 19.300 art. 30" ["is_dia"] (inferred := true) ++
  stays evaluating .publishRadioNotices .titular "Ley 19.300 art. 30 ter" ++
  -- agency reports and the SMA notice of each PAS request
  -- HIF-114: a report answers the SEA's request and never moves the case. The norms neither
  -- allow nor forbid one while the Adenda is pending or during a new round, and the record has
  -- them in every real case; a late one is recorded but not considered (Ley 19.300 art. 81 a).
  stays [.admitted, .adendaReview] .agencyReport .oaeca "Ley 19.300 art. 9; RSEIA arts. 35, 40, 47, 52" ++
  -- The norms are silent on these states.
  stays [.awaitingAdenda, .newParticipationRound] .agencyReport .oaeca
    "Ley 19.300 art. 9; RSEIA arts. 35, 47" (inferred := true) ++
  stays ([.filed] ++ evaluating) .notifySmaOfPas .oaeca "RSEIA art. 109; Ley 19.300 art. 24" ["pas_requested"] ++
  -- participation, first rounds (new rounds above)
  stays [.admitted] .requestPac .citizen "Ley 19.300 art. 30 bis; RSEIA art. 94" ["is_dia"] ++
  -- HIF-168 (rehearsal 3): a PAC opens once: `pac_unopened` (no PAC opening or closing step yet) is
  -- derived from the case's history (the TLA spec's OpenPac needs pac = "due").
  stays [.admitted] .openPac .sea "Ley 19.300 arts. 29, 30 bis; RSEIA arts. 90, 94" ["pac_due", "pac_unopened"] ++
  -- HIF-168: only an open PAC can be closed; `pac_open` is derived from the case's history, as
  -- `participation_closed` is (the TLA spec's ClosePac needs pac = "open"). The spec reopens the
  -- PAC for a new round; the app keeps the round as its own window, closed by its own step.
  stays evaluating .closePac .sea "Ley 19.300 arts. 29, 30 bis" ["pac_open"] ++
  stays [.admitted] .openPcpi .sea "RSEIA art. 85" ["is_eia", "indigenous_directly_affected"] ++
  -- HIF-118: a DIA's PAC is not tied to admission; the list of DIAs comes out the next month and
  -- the request window runs 30 días from it, so it often opens after the first ICSARA, whose
  -- complementary round carries the observations admitted later (RSEIA art. 53).
  stays [.awaitingAdenda, .adendaReview] .requestPac .citizen
    "Ley 19.300 art. 30 bis; RSEIA arts. 53, 93, 94" ["is_dia"] ++
  stays [.adendaReview] .openPac .sea
    "Ley 19.300 art. 30 bis; RSEIA arts. 53, 94" ["is_dia", "pac_due", "pac_unopened"] ++
  -- A DIA's PAC lasts 20 días and ends with them; no act closes it (Ley 19.300 art. 30 bis).
  stays [.admitted, .adendaReview] .pacPeriodEnds .clock
    "Ley 19.300 art. 30 bis; RSEIA art. 94" ["is_dia", "pac_period_lapsed"] ++
  -- While the Adenda is pending the evaluation clock is suspended; whether an open DIA PAC is
  -- suspended too, and whether one may be ordered then, the norms do not say (RSEIA arts. 50, 94):
  -- the norms are silent on this state.
  stays [.awaitingAdenda] .openPac .sea
    "Ley 19.300 art. 30 bis; RSEIA arts. 53, 94"
    ["is_dia", "pac_due", "pac_unopened"] (inferred := true) ++
  stays [.awaitingAdenda] .pacPeriodEnds .clock
    "Ley 19.300 art. 30 bis; RSEIA art. 94"
    ["is_dia", "pac_period_lapsed"] (inferred := true) ++
  -- The norms fix no start for the PCPI; in SEA practice it runs alongside the ICSARA rounds and
  -- must end before the ICE (SEA PCPI instructivo 2025, §§ 1.4, 4.1.1).
  stays [.awaitingAdenda, .adendaReview] .openPcpi .sea
    "RSEIA art. 85; instructivo PCPI del SEA, 2025-12-24, §§ 1.4, 4.1.1"
    ["is_eia", "indigenous_directly_affected"] (inferred := true) ++
  -- Only an open (or due) PCPI can be closed: `pcpi_open` is derived like `pac_open`.
  stays evaluating .closePcpi .sea "RSEIA art. 85" ["pcpi_open"] ++
  stays [.admitted] .holdIndigenousMeetings .sea "RSEIA art. 86" ["indigenous_land_nearby"]

end Seia
