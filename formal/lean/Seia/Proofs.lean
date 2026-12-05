import Seia.Table

/-! # Properties of the table (ADR-0016) -/
namespace Seia

/-- Each (state, event, actor) has at most one row, so a step is deterministic. -/
theorem table_deterministic :
    (table.map fun t => (t.source, t.event, t.actor)).Nodup := by decide

/-- Only the SEA can admit a filed project (RSEIA art. 31). -/
theorem only_sea_admits (a : Actor) (s' : State) (h : step table .filed .admit a = some s') :
    a = .sea := by
  cases a <;> simp_all [step, table, phase0, phase1_2, stays, evaluating]

/-- The SEA can admit a filed project: the rule is not vacuous. -/
theorem sea_admits : step table .filed .admit .sea = some .admitted := by decide

/-- Every row cites a legal source. -/
theorem every_row_cites_a_source : table.all (fun t => t.legalSource != "") = true := by decide

/-- Progress (phases 0-2): every state of these phases that is not terminal has a row out.
The ICE belongs to phase 3, which continues from it. -/
theorem progress_phases_0_2 :
    (State.all.filter (fun s => s.phase ≤ 2)).all
      (fun s => s.terminal || table.any (·.source == s)) = true := by decide

/-- Terminal states have no row out. -/
theorem terminal_states_are_dead_ends :
    table.all (fun t => !t.source.terminal) = true := by decide

/-- Actor authorisation: each event is fired by exactly one actor across the table. -/
theorem one_actor_per_event :
    Event.all.all (fun e => ((table.filter (·.event == e)).map (·.actor)).eraseDups.length ≤ 1) = true := by
  decide

/-- The clock stops only through an ICSARA from the SEA: every row entering a clock-stopped
state from a running one is `issueIcsara` by the SEA (RSEIA arts. 38, 50). -/
theorem clock_stops_only_on_icsara :
    table.all (fun t => !t.target.clockStopped || t.source.clockStopped ||
      (t.event == .issueIcsara && t.actor == .sea)) = true := by decide

/-- No row of phases 0-2 rests on an inferred fact, so no proof above depends on one. -/
theorem no_inferred_rows : table.all (fun t => !t.inferred) = true := by decide

end Seia
