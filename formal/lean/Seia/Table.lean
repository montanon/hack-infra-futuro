import Seia.Phase0
import Seia.Phase1_2
import Seia.Phase3
import Seia.Phase4
import Seia.Phase5

/-! # The whole table: the phase modules joined, in phase order. -/
namespace Seia

def table : List Transition := phase0 ++ phase1_2 ++ phase3 ++ phase4 ++ phase5

end Seia
