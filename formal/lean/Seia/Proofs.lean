import Seia.Table

/-! # Properties of the table (ADR-0016) -/
namespace Seia

/-- Each (state, event, actor) has at most one row, so a step is deterministic. -/
theorem table_deterministic :
    (table.map fun t => (t.source, t.event, t.actor)).Nodup := by decide

/-- Only the SEA can admit a filed project (RSEIA art. 31). -/
theorem only_sea_admits (a : Actor) (s' : State) (h : step table .filed .admit a = some s') :
    a = .sea := by
  cases a <;> simp_all [step, table, phase1_2]

/-- The SEA can admit a filed project: the rule is not vacuous. -/
theorem sea_admits : step table .filed .admit .sea = some .admitted := by decide

/-- Every row cites a legal source. -/
theorem every_row_cites_a_source : table.all (fun t => t.legalSource != "") = true := by decide

end Seia
