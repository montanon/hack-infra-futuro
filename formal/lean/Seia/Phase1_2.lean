import Seia.Kernel

/-! # Phases 1-2: filing, admission and evaluation (process-map.md). Spike: one row. -/
namespace Seia

def phase1_2 : List Transition := [
  { source := .filed, event := .admit, actor := .sea, target := .admitted,
    legalSource := "RSEIA art. 31" }
]

end Seia
