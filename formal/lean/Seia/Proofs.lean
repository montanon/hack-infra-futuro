import Seia.Table

/-! # Properties of the table (ADR-0018)

Safety theorems (determinism, authorisation, guards, the clock) hold over the whole table,
inferred rows included. Liveness theorems (progress, reachability) are proved over `certain`,
the rows that rest on no inferred fact, so none depends on one. `inferred_rows` lists them. -/
-- The reachability proofs evaluate `reach` over the whole table by `decide`: they need more
-- recursion and heartbeats than the defaults (about a minute in all).
set_option maxRecDepth 100000
set_option maxHeartbeats 4000000

namespace Seia

/-- The rows resting on no inferred fact. -/
def certain : List Transition := table.filter (!·.inferred)

/-- Each (state, event, actor) has at most one row, so a step is deterministic. -/
theorem table_deterministic :
    (table.map fun t => (t.source, t.event, t.actor)).Nodup := by decide

/-- Only the SEA can admit a filed project (RSEIA art. 31). -/
theorem only_sea_admits (a : Actor) (facts : List String) (s' : State)
    (h : step table .filed .admit a facts = some s') : a = .sea := by
  obtain ⟨t, hmem, hs, he, ha, -, -⟩ := step_follows_a_row table .filed .admit a facts s' h
  have : ∀ t ∈ table, t.source = .filed → t.event = .admit → t.actor = .sea := by decide
  exact ha ▸ this t hmem hs he

/-- The SEA can admit a filed project: the rule is not vacuous. -/
theorem sea_admits : step table .filed .admit .sea = some .admitted := by decide

/-- Guards are enforced: a DIA cannot be filed unless the project has no art. 11 effect. -/
theorem dia_needs_no_art_11_effect :
    step table .toBeFiled .fileDia .titular [] = none ∧
    step table .toBeFiled .fileDia .titular ["no_art_11_effect"] = some .filed := by decide

/-- Every row cites a legal source. -/
theorem every_row_cites_a_source : table.all (fun t => t.legalSource != "") = true := by decide

/-- The states whose only way on rests on an inferred row: what follows an annulment by the
Tribunal, and a casación against it. Liveness below is proved without them. -/
def inferredExits : List State :=
  [.annulledOnFavourable, .annulledOnUnfavourable,
   .cassationOnAnnulmentFavourable, .cassationOnAnnulmentUnfavourable]

theorem inferred_exits_are_exactly_these :
    (State.all.filter fun s => !s.terminal && s.phase ≤ 4 &&
      !certain.any (fun t => t.source == s && t.target != s && t.event != .withdraw &&
        !inferredExits.contains t.target)) = inferredExits := by decide

/-- Progress (phases 0-4): every state of these phases that is not terminal and not in
`inferredExits` has a certain row, other than withdrawal, that moves the case to another state.
The firm favourable RCA and the deemed approval belong to phase 5. -/
theorem progress_phases_0_4 :
    (State.all.filter (fun s => s.phase ≤ 4 && !inferredExits.contains s)).all
      (fun s => s.terminal || certain.any (fun t => t.source == s && t.target != s && t.event != .withdraw)) = true := by
  decide

/-- From every non-terminal state of phases 0-2, the ICE is reachable through certain rows
without withdrawing (guards aside): no state is a trap. -/
theorem ice_reachable_from_every_open_state :
    (State.all.filter (fun s => s.phase ≤ 2 && !s.terminal)).all
      (fun s => (reach (certain.filter (·.event != .withdraw)) 16 [s]).contains .iceIssued) = true := by
  decide

/-- From every open state of phases 0-4 (but the inferred exits) a firm RCA or a deemed
approval is reachable through certain rows without withdrawing: no case is stuck. -/
theorem a_final_decision_is_reachable_from_every_open_state :
    (State.all.filter (fun s => s.phase ≤ 4 && !s.terminal && !inferredExits.contains s)).all
      (fun s => (reach (certain.filter (·.event != .withdraw)) 40 [s]).any
        (fun r => r == .rcaFirmFavourable || r == .rcaFirmUnfavourable || r == .deemedApproved)) = true := by
  decide

/-- Terminal states have no row out. -/
theorem terminal_states_are_dead_ends : table.all (fun t => !t.source.terminal) = true := by decide

/-- Actor authorisation, phases 0-2: each event is fired by exactly one actor (with
`step_follows_a_row`, a step is only ever taken by its row's actor). -/
theorem one_actor_per_event_phases_0_2 :
    Event.all.all (fun e =>
      (((phase0 ++ phase1_2).filter (·.event == e)).map (·.actor)).eraseDups.length ≤ 1) = true := by
  decide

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
      (!([.fileReclamacion, .sueInTribunal, .fileCasacion].contains t.event)
        || t.actor == .titular || (t.actor == .citizen && t.guards.contains "has_standing"))) = true := by
  decide

/-- No RCA without an ICE: with every row out of the ICE removed, no RCA state (favourable,
unfavourable, deemed, at any stage of review) can be reached from a project idea. -/
theorem no_rca_without_ice :
    (reach (table.filter (·.source != .iceIssued)) 40 [.idea]).all
      (fun s => !(favourable ++ unfavourable).contains s) = true := by decide

/-- The deemed grant: the only way to a deemed approval is the SEA's certificate after a
denuncia and 5 días, and the only way to a denounced delay is the proponent's denuncia after
the decision period lapsed (Ley 19.880 art. 64). -/
theorem deemed_grant_needs_denuncia_and_5_dias :
    table.all (fun t => t.target != .deemedApproved || t.source == .deemedApproved ||
      (t.source == .delayDenounced && t.event == .certifyDeemedApproval &&
       t.guards.contains "denuncia_plus_5_dias")) = true ∧
    table.all (fun t => t.target != .delayDenounced || t.source == .delayDenounced ||
      (t.source == .iceIssued && t.event == .denounceDelay &&
       t.guards.contains "decision_period_lapsed")) = true := by decide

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
  decide

/-- A reversal flips the direction of the RCA; every other outcome keeps it. -/
theorem only_a_reversal_flips_the_rca :
    table.all (fun t =>
      !(favourable.contains t.source && unfavourable.contains t.target ||
        unfavourable.contains t.source && favourable.contains t.target) ||
      t.event == .upholdReclamacionReversing) = true := by decide

/-- The clock is stopped while the Adenda is awaited and during a new participation round. -/
theorem clock_stopped_states :
    State.awaitingAdenda.clockStopped = true ∧ State.newParticipationRound.clockStopped = true ∧
    State.adendaReview.clockStopped = false := by decide

/-- The clock stops only by the SEA's act: an ICSARA, or a new participation round after a
substantive Adenda (RSEIA arts. 38, 50, 92, 96). -/
theorem clock_stops_only_by_the_sea :
    table.all (fun t => !t.target.clockStopped || t.source.clockStopped ||
      ((t.event == .issueIcsara || t.event == .openNewParticipationRound) && t.actor == .sea)) = true := by
  decide

/-- The rows resting on inferred facts: the compliance-programme and court routes in, who
records that an early termination is firm, who publishes the monthly DIA list, and what
follows an annulment or a quashed sentence. -/
theorem inferred_rows :
    ((table.filter (·.inferred)).map (·.event)).eraseDups =
      [.complianceProgrammeSendsIn, .courtOrdersEntry, .terminationFirm, .publishDiaList,
       .becomesFirm, .supremeCourtRejectsCasacion, .supremeCourtUpholdsCasacion] := by
  decide

end Seia
