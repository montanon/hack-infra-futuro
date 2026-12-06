import Seia.Table

/-! # Properties of the table (ADR-0018)

Safety theorems (determinism, authorisation, guards, the clock) hold over the whole table,
inferred rows included. Liveness theorems (progress, reachability) are proved over `certain`,
the rows that rest on no inferred fact, so none depends on one. `inferred_rows` lists them. -/
-- The theorems that evaluate the whole table by `decide` need more recursion than the
-- default. Proofs use `decide +kernel`: the kernel evaluates and checks them directly.
set_option maxRecDepth 100000

namespace Seia

/-- The rows resting on no inferred fact. -/
def certain : List Transition := table.filter (!·.inferred)

/-- Each (state, event, actor) has at most one row, so a step is deterministic. -/
theorem table_deterministic :
    (table.map fun t => (t.source, t.event, t.actor)).Nodup := by decide +kernel

/-- Only the SEA can admit a filed project (RSEIA art. 31). -/
theorem only_sea_admits (a : Actor) (facts : List String) (s' : State)
    (h : step table .filed .admit a facts = some s') : a = .sea := by
  obtain ⟨t, hmem, hs, he, ha, -, -⟩ := step_follows_a_row table .filed .admit a facts s' h
  have : ∀ t ∈ table, t.source = .filed → t.event = .admit → t.actor = .sea := by decide +kernel
  exact ha ▸ this t hmem hs he

/-- The SEA can admit a filed project: the rule is not vacuous. -/
theorem sea_admits : step table .filed .admit .sea = some .admitted := by decide +kernel

/-- Guards are enforced: a DIA cannot be filed unless the project has no art. 11 effect. -/
theorem dia_needs_no_art_11_effect :
    step table .toBeFiled .fileDia .titular [] = none ∧
    step table .toBeFiled .fileDia .titular ["no_art_11_effect"] = some .filed := by decide +kernel

/-- An agency report never moves a case: every `agency_report` row is a self-loop (HIF-114). -/
theorem agency_reports_never_move_a_case :
    table.all (fun t => t.event != .agencyReport || t.target == t.source) = true := by decide +kernel

/-- The ICE visación (RSEIA art. 44) is an agency's, for an EIA only, before the vote, and it
never moves the case, so it can never block or decide the vote (HIF-116). -/
theorem ice_visacion_is_an_eia_only_self_loop_before_the_vote :
    table.all (fun t => t.event != .visaIce ||
      (t.target == t.source && t.actor == .oaeca && t.guards.contains "is_eia" &&
       [State.iceIssued, .awaitingPermit, .delayDenounced].contains t.source)) = true ∧
    (table.filter (·.event == .visaIce)).length = 3 := by decide +kernel

/-- A DIA's PAC ends when its 20 días run out (Ley 19.300 art. 30 bis): only the clock records it,
only for a DIA, only once the period has lapsed, and it never moves the case (HIF-118). -/
theorem a_dias_pac_ends_by_the_clock :
    table.all (fun t => t.event != .pacPeriodEnds ||
      (t.actor == .clock && t.target == t.source && t.guards.contains "is_dia" &&
       t.guards.contains "pac_period_lapsed")) = true := by decide +kernel

/-- Participation opens only during the evaluation: never once the ICE is out (HIF-118). -/
theorem participation_opens_before_the_ice :
    table.all (fun t => !([Event.requestPac, .openPac, .openPcpi].contains t.event) ||
      [State.admitted, .awaitingAdenda, .adendaReview].contains t.source) = true := by decide +kernel

/-- Every row cites a legal source. -/
theorem every_row_cites_a_source : table.all (fun t => t.legalSource != "") = true := by decide +kernel

/-- The states with no certain row out: their only exits rest on what the corpus does not say
(the Corte Suprema's rulings on casación). -/
def noCertainExit : List State :=
  [.cassationOnFavourable, .cassationOnUnfavourable,
   .cassationOnAnnulmentFavourable, .cassationOnAnnulmentUnfavourable]

/-- Progress (phases 0-4): every open state of these phases but `noCertainExit` has a certain
row, other than withdrawal, that moves the case to another state; `noCertainExit` has an
inferred one. The firm favourable RCA and the deemed approval belong to phase 5. -/
theorem progress_phases_0_4 :
    (State.all.filter (fun s => s.phase ≤ 4 && !s.terminal)).all (fun s =>
      (if noCertainExit.contains s then table else certain).any
        (fun t => t.source == s && t.target != s && t.event != .withdraw)) = true ∧
    noCertainExit.all (fun s =>
      !certain.any (fun t => t.source == s && t.target != s && t.event != .withdraw)) = true := by
  decide +kernel

/-- From every non-terminal state of phases 0-2, the ICE is reachable through certain rows
without withdrawing (guards aside): no state is a trap. -/
theorem ice_reachable_from_every_open_state :
    (State.all.filter (fun s => s.phase ≤ 2 && !s.terminal)).all
      (fun s => (reach (certain.filter (·.event != .withdraw)) 16 [s]).contains .iceIssued) = true := by
  decide +kernel

/-- The states from which `rows` can reach one of `seen` (a backward search: one pass for all
states, instead of a forward search from each). -/
def coReach (rows : List Transition) : Nat → List State → List State
  | 0, seen => seen
  | n + 1, seen =>
    let prev := rows.filter (fun t => seen.contains t.target && !seen.contains t.source) |>.map (·.source)
    coReach rows n (seen ++ prev.eraseDups)

/-- The states from which a firm RCA or a deemed approval is reachable through `rows`, without
withdrawing (guards aside: a path exists, not that its facts will hold). The fuel is the number
of states, so the search reaches its fixpoint. -/
def decidable (rows : List Transition) : List State :=
  coReach (rows.filter (·.event != .withdraw)) State.all.length
    [.rcaFirmFavourable, .rcaFirmUnfavourable, .deemedApproved]

def decisionReachable (rows : List Transition) (s : State) : Bool := (decidable rows).contains s

/-- The court states, from which a final decision is reachable only through inferred rows (the
casación term, when a sentence is firm, what follows an annulment). -/
def needsInferredRows : List State :=
  [.tribunalOnFavourable, .tribunalOnUnfavourable, .sentencedOnFavourable,
   .sentencedOnUnfavourable, .annulledOnFavourable, .annulledOnUnfavourable,
   .cassationOnFavourable, .cassationOnUnfavourable, .cassationOnAnnulmentFavourable,
   .cassationOnAnnulmentUnfavourable]

/-- No case is stuck: from every open state of phases 0-4 a final decision is reachable through
certain rows, except exactly the court states, which reach one once the inferred rows count. -/
theorem a_final_decision_is_reachable_from_every_open_state :
    (State.all.filter (fun s => s.phase ≤ 4 && !s.terminal && !decisionReachable certain s)) =
      needsInferredRows ∧
    (State.all.filter (fun s => s.phase ≤ 4 && !s.terminal)).all (decisionReachable table) = true := by
  decide +kernel


/-- The rows of one regime (ADR-0033): those not guarded by the other regime. -/
def inRegime (other : String) (rows : List Transition) : List Transition :=
  rows.filter (!·.guards.contains other)

/-- Liveness holds in each regime on its own (ADR-0033): progress and the reachability of a final
decision, as above, over the rows of that regime only. -/
theorem liveness_in_each_regime :
    [lawFrom21850, lawBefore21850].all (fun other =>
      (State.all.filter (fun s => s.phase ≤ 4 && !s.terminal && !noCertainExit.contains s)).all
        (fun s => (inRegime other certain).any
          (fun t => t.source == s && t.target != s && t.event != .withdraw)) &&
      (State.all.filter (fun s => s.phase ≤ 4 && !s.terminal &&
        !decisionReachable (inRegime other certain) s)) == needsInferredRows &&
      (State.all.filter (fun s => s.phase ≤ 4 && !s.terminal)).all
        (decisionReachable (inRegime other table))) = true := by
  decide +kernel

/-- Terminal states have no row out. -/
theorem terminal_states_are_dead_ends : table.all (fun t => !t.source.terminal) = true := by decide +kernel

/-- Actor authorisation: each event is fired by exactly one actor across the table (with
`step_follows_a_row`, a step is only ever taken by its row's actor), except the challenges,
which the proponent or a third party may bring, and the reclamación's decision, which the
instrument assigns (below). -/
def multiActorEvents : List Event :=
  [.fileReposicion, .fileReclamacion, .rejectReclamacion, .upholdReclamacionModifying,
   .upholdReclamacionReversing, .sueInTribunal, .appealInterlocutory, .fileCasacion,
   .requestInvalidacion, .sueOnInvalidacion, .requestRevision]

theorem one_actor_per_event :
    (Event.all.filter fun e =>
      (((table.filter (·.event == e)).map (·.actor)).eraseDups.length > 1)) = multiActorEvents := by
  decide +kernel

/-- Actor authorisation, phases 3-4: the SEA qualifies; only courts rule in court; the
reclamación is decided by the Director Ejecutivo on a DIA and the Comité de Ministros on an
EIA (Ley 19.300 art. 20); only the proponent or a third party with standing challenges. -/
theorem actors_phases_3_4 :
    (phase3 ++ phase4).all (fun t =>
      (!([.qualifyFavourably, .qualifyWithConditions, .qualifyUnfavourably, .certifyDeemedApproval].contains t.event)
        || t.actor == .sea) &&
      (!([.tribunalConfirms, .tribunalAnnuls, .grantInjunction, .supremeCourtRejectsCasacion,
         .supremeCourtUpholdsCasacion].contains t.event) || t.actor == .court) &&
      (!([.rejectReclamacion, .upholdReclamacionModifying, .upholdReclamacionReversing].contains t.event)
        || (t.actor == .sea && t.guards.contains "is_dia")
        || (t.actor == .ministers && t.guards.contains "is_eia")) &&
      (!([.fileReclamacion, .sueInTribunal, .fileCasacion, .appealInterlocutory].contains t.event)
        || t.actor == .titular || (t.actor == .citizen && t.guards.contains "actor_has_standing"))) = true := by
  decide +kernel

/-- The clock is system-only: across the whole table it fires only lapse events, and every
clock row names the period whose lapse it records. -/
theorem clock_fires_only_on_a_lapse :
    table.all (fun t => t.actor != .clock ||
      ([Event.becomesFirm, .deemedRejection, .permitDeemedGranted, .pacPeriodEnds].contains t.event &&
        t.guards.any (fun g => ["permit_period_lapsed", "decision_period_lapsed", "pac_period_lapsed",
          "reclamacion_period_lapsed", "court_period_lapsed", "casacion_period_lapsed"].contains g))) = true := by
  decide +kernel

/-- Only those who filed the reclamación may sue (Ley 20.600 art. 18 N° 5). -/
theorem only_reclamantes_sue :
    table.all (fun t => t.event != .sueInTribunal || t.guards.contains "actor_filed_reclamacion") = true := by
  decide +kernel

/-- No RCA without an ICE: with every row out of the ICE removed, no RCA state (favourable,
unfavourable, deemed, at any stage of review) can be reached from a project idea. -/
theorem no_rca_without_ice :
    (reach (table.filter (·.source != .iceIssued)) 40 [.idea]).all
      (fun s => !(favourable ++ unfavourable).contains s) = true ∧
    -- not vacuous: with the ICE's rows, both directions of the RCA are reached
    ((reach table 40 [.idea]).contains .rcaFavourable &&
      (reach table 40 [.idea]).contains .rcaUnfavourable) = true := by decide +kernel

/-- The deemed grant: the only way to a deemed approval is the SEA's certificate after a
denuncia and 5 días, and the only way to a denounced delay is the proponent's denuncia after
the decision period lapsed (Ley 19.880 art. 64). -/
theorem deemed_grant_needs_denuncia_and_5_dias :
    table.all (fun t => t.target != .deemedApproved || t.source == .deemedApproved ||
      (t.source == .delayDenounced && t.event == .certifyDeemedApproval &&
       t.guards.contains "denuncia_plus_5_dias")) = true ∧
    table.all (fun t => t.target != .delayDenounced || t.source == .delayDenounced ||
      (t.source == .iceIssued && t.event == .denounceDelay &&
       t.guards.contains "decision_period_lapsed")) = true ∧
    -- and once denounced, the SEA may still decide only within the 5 días
    table.all (fun t => t.source != .delayDenounced ||
      ![Event.qualifyFavourably, .qualifyWithConditions, .qualifyUnfavourably].contains t.event ||
      t.guards.contains "within_5_dias_of_denuncia") = true := by decide +kernel

/-- Every appeal outcome is defined: each reclamación state has the four outcomes (rejected,
upheld by modification, upheld by reversal, deemed rejected), each Tribunal state both
sentences, each casación both rulings. -/
theorem every_appeal_outcome_leads_somewhere :
    let has (s : State) (e : Event) := table.any (fun t => t.source == s && t.event == e)
    ([State.reclamacionOnFavourable, .reclamacionOnUnfavourable].all fun s =>
        [Event.rejectReclamacion, .upholdReclamacionModifying, .upholdReclamacionReversing,
         .deemedRejection].all (has s)) &&
    ([State.tribunalOnFavourable, .tribunalOnUnfavourable].all fun s =>
        [Event.tribunalConfirms, .tribunalAnnuls].all (has s)) &&
    ([State.cassationOnFavourable, .cassationOnUnfavourable, .cassationOnAnnulmentFavourable,
      .cassationOnAnnulmentUnfavourable].all fun s =>
        [Event.supremeCourtRejectsCasacion, .supremeCourtUpholdsCasacion].all (has s)) = true := by
  decide +kernel

/-- No permit is granted under an annulled RCA, nor on a reversal not yet in effect
(Ley 19.300 art. 20 e). -/
theorem permits_only_under_an_rca_in_force :
    -- every permit row starts from a state where its RCA is in force, unsuspended, and, before a
    -- court, not a pending reversal
    table.all (fun t =>
      (![Event.grantPasEnvironmental, .grantPasMixed].contains t.event ||
        (inForceFavourable.contains t.source && (inForceGuards t.source).all t.guards.contains)) &&
      (t.event != .denyRelatedPermits ||
        (inForceUnfavourable.contains t.source && (inForceGuards t.source).all t.guards.contains))) = true ∧
    -- not vacuous: every state in force has its permit rows
    inForceFavourable.all (fun s => table.any (fun t => t.source == s && t.event == .grantPasEnvironmental)) = true ∧
    inForceUnfavourable.all (fun s => table.any (fun t => t.source == s && t.event == .denyRelatedPermits)) = true ∧
    -- and the in-force states leave out the annulled ones and the pending reversals
    ([State.annulledOnFavourable, .annulledOnUnfavourable, .cassationOnAnnulmentFavourable,
      .cassationOnAnnulmentUnfavourable, .reversedToFavourable, .reversedToUnfavourable].all
        fun s => !(inForceFavourable ++ inForceUnfavourable).contains s) = true := by
  decide +kernel

/-- A reversal flips the direction of the RCA; every other outcome keeps it. -/
theorem only_a_reversal_flips_the_rca :
    table.all (fun t =>
      !(favourable.contains t.source && unfavourable.contains t.target ||
        unfavourable.contains t.source && favourable.contains t.target) ||
      t.event == .upholdReclamacionReversing) = true := by decide +kernel

/-- The clock is stopped while the Adenda is awaited and during a new participation round. -/
theorem clock_stopped_states :
    State.awaitingAdenda.clockStopped = true ∧ State.newParticipationRound.clockStopped = true ∧
    State.adendaReview.clockStopped = false := by decide +kernel

/-- The clock stops only by the SEA's act: an ICSARA, or a new participation round after a
substantive Adenda (RSEIA arts. 38, 50, 92, 96). -/
theorem clock_stops_only_by_the_sea :
    table.all (fun t => !t.target.clockStopped || t.source.clockStopped ||
      ((t.event == .issueIcsara || t.event == .openNewParticipationRound) && t.actor == .sea)) = true := by
  decide +kernel

/-- The rows resting on inferred facts: the compliance-programme and court routes in, who
records that an early termination is firm, who publishes the monthly DIA list, what follows
an annulment or a quashed sentence, and in phase 5 the provisional suspension and its end,
the return to execution after a sanction, and what follows a rejected compliance programme or
a consulta the Tribunal does not approve; and the claim against an invalidación decision before
Ley 21.850 (`Recursos`), only where the project has an RCA, whose reach over it is unverified. -/
theorem inferred_rows :
    ((table.filter (·.inferred)).map (·.event)).eraseDups =
      [.complianceProgrammeSendsIn, .courtOrdersEntry, .terminationFirm, .publishDiaList, .agencyReport,
       .openPac, .pacPeriodEnds, .openPcpi, .becomesFirm, .supremeCourtRejectsCasacion, .reopenAfterAnnulment,
       .supremeCourtUpholdsCasacion, .orderProvisionalSuspension, .liftProvisionalSuspension,
       .rejectComplianceProgramme, .consultaRejects, .payFineWithDiscount,
        .tribunalUpholdsSanction, .tribunalAnnulsSanction, .sueOnInvalidacion] ∧
    (table.filter (·.inferred)).length = 104 ∧
    -- in phases 3-4, only rows out of the court states are inferred
    (phase3 ++ phase4).all (fun t => !t.inferred || needsInferredRows.contains t.source) = true := by
  decide +kernel

/-- Revisión is enabled only while the RCA is being executed (Ley 19.300 art. 25 quinquies),
needs its grounds, and the revisión state is entered only that way. -/
theorem revision_only_while_executing :
    table.all (fun t => t.event != .requestRevision ||
      (t.source == .executing && t.guards.contains "revision_grounds")) = true ∧
    table.all (fun t => t.target != .revisionUnderway || t.event == .requestRevision ||
      t.source == .revisionUnderway) = true ∧
    -- not vacuous
    (step table .executing .requestRevision .sea ["revision_grounds"]).isSome = true := by decide +kernel

/-- Caducidad: the SEA declares it only after the SMA has verified the lapse or required it for
grave, repeated infringements (Ley 19.300 art. 25 ter; RSEIA art. 73; LOSMA art. 3 l). -/
theorem caducidad_needs_the_sma_then_the_sea :
    table.all (fun t => t.target != .rcaLapsed ||
      (t.source == .lapseVerified && t.event == .declareLapse && t.actor == .sea)) = true ∧
    table.all (fun t => t.target != .lapseVerified || t.source == .lapseVerified ||
      (t.event == .requireLapseDeclaration && t.actor == .sma &&
        (t.guards.contains "five_anos_without_execution" ||
         t.guards.contains "grave_repeated_infringements"))) = true ∧
    -- and once execution has started, only infringements can end in caducidad
    table.all (fun t => t.source != .executing || t.target != .lapseVerified ||
      t.guards.contains "grave_repeated_infringements") = true ∧
    -- not vacuous: a firm RCA can lapse
    (reach table 4 [.rcaFirmFavourable]).contains .rcaLapsed = true := by decide +kernel

/-- Actor authorisation, phase 5: the SMA inspects, charges, sanctions and requires caducidad;
the SEA declares it and decides a revisión; only the Tribunal rules on consultas and claims;
the proponent reports execution, files a programme and claims. Closure and revocation need a
grave or gravísima infringement (LOSMA art. 39). -/
theorem actors_phase_5 :
    let by_ (a : Actor) (es : List Event) (t : Transition) := !es.contains t.event || t.actor == a
    phase5.all (fun t =>
      by_ .sma [.requireLapseDeclaration, .inspect, .orderProvisionalSuspension,
        .liftProvisionalSuspension, .formulateCharges, .approveComplianceProgramme,
        .rejectComplianceProgramme, .declareProgrammeMet, .declareProgrammeBreached,
        .imposeWarningOrFine, .orderClosure, .revokeRca] t &&
      by_ .sea [.declareLapse, .decideRevision] t &&
      by_ .court [.consultaApproves, .consultaRejects, .tribunalUpholdsSanction,
        .tribunalAnnulsSanction] t &&
      by_ .titular [.reportExecutionStart, .fileComplianceProgramme, .claimAgainstSma,
        .payFineWithDiscount] t &&
      (![Event.orderClosure, .revokeRca].contains t.event ||
        t.guards.contains "class_grave_or_gravisima") &&
      (t.event != .requestRevision || t.actor != .citizen ||
        t.guards.contains "actor_directly_affected")) = true ∧
    -- a revoked RCA only through the Tribunal's consulta
    table.all (fun t => t.target != .rcaRevoked ||
      (t.source == .revocationInConsulta && t.actor == .court)) = true := by decide +kernel

/-- Progress, phase 5: every open state has a certain way out, except a provisional suspension
and a sanction before the Tribunal, whose outcomes the corpus does not state (their rows are
inferred); with the inferred rows, every one has a way out. -/
theorem progress_phase_5 :
    (State.all.filter (fun s => s.phase == 5 && !s.terminal &&
      !certain.any (fun t => t.source == s && t.target != s))) =
      [.provisionallySuspended, .sanctionChallenged] ∧
    (State.all.filter (fun s => s.phase == 5 && !s.terminal)).all
      (fun s => table.any (fun t => t.source == s && t.target != s)) = true := by decide +kernel


/-- The regime (ADR-0033). No row names both regimes, and every regime-guarded row is a recurso
or appeal row Ley 21.850 changed. Before it, a party who requested invalidación may take the
decision to the Tribunal Ambiental (Ley 20.600 art. 17 N° 8); from it, no row allows that. And
art. 20 g's deemed rejection exists only from Ley 21.850. -/
theorem regime_rows :
    table.all (fun t => !(t.guards.contains lawBefore21850 && t.guards.contains lawFrom21850)) = true ∧
    (table.filter (fun t => t.guards.contains lawBefore21850 || t.guards.contains lawFrom21850)).all
      (fun t => t.event == .sueOnInvalidacion || t.event == .deemedRejection) = true ∧
    step table .rcaFavourable .sueOnInvalidacion .citizen
      [lawBefore21850, "actor_requested_invalidacion", "within_court_period", "actor_has_standing"]
      = some .rcaFavourable ∧
    step table .rcaFavourable .sueOnInvalidacion .citizen
      [lawFrom21850, "actor_requested_invalidacion", "within_court_period", "actor_has_standing"]
      = none ∧
    step table .reclamacionOnFavourable .deemedRejection .clock
      [lawBefore21850, "decision_period_lapsed", "decision_requested"] = none ∧
    step table .reclamacionOnFavourable .deemedRejection .clock
      [lawFrom21850, "decision_period_lapsed", "decision_requested"] = some .decidedOnFavourable := by
  decide +kernel

end Seia
