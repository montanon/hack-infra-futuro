import Seia.Table

/-! # Properties of the table (ADR-0016)

Every theorem quantifies over the whole table, inferred rows included, so none of them relies
on an inferred row being right; `inferred_rows` lists those rows so a change shows up here. -/
namespace Seia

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

/-- Progress (phases 0-2): every state of these phases that is not terminal has a row that
moves the case to another state. The ICE belongs to phase 3, which continues from it. -/
theorem progress_phases_0_2 :
    (State.all.filter (fun s => s.phase ≤ 2)).all
      (fun s => s.terminal || table.any (fun t => t.source == s && t.target != s)) = true := by
  decide

/-- The ICE can be reached from a project idea (guards aside). -/
theorem ice_reachable_from_idea : (reach table 12 [.idea]).contains .iceIssued = true := by decide

/-- Terminal states have no row out. -/
theorem terminal_states_are_dead_ends : table.all (fun t => !t.source.terminal) = true := by decide

/-- Actor authorisation: each event is fired by exactly one actor across the table (with
`step_follows_a_row`, a step is only ever taken by its row's actor). -/
theorem one_actor_per_event :
    Event.all.all (fun e => ((table.filter (·.event == e)).map (·.actor)).eraseDups.length ≤ 1) = true := by
  decide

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

/-- The rows resting on inferred facts: a court ruling sending a project in, and who publishes
the monthly DIA list. -/
theorem inferred_rows :
    ((table.filter (·.inferred)).map (·.event)).eraseDups = [.courtOrdersEntry, .publishDiaList] := by
  decide

end Seia
