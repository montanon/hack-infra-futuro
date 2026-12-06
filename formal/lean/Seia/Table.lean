import Seia.Phase0
import Seia.Phase1_2

/-! # The whole table: the phase modules joined, in phase order. -/
namespace Seia

def table : List Transition := phase0 ++ phase1_2

end Seia
