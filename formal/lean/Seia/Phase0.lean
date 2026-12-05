import Seia.Kernel

/-! # Phase 0: before filing (process-map.md, "0 · Before filing") -/
namespace Seia

def phase0 : List Transition := [
  { source := .idea, event := .requestPertinencia, actor := .titular,
    target := .pertinenciaRequested, legalSource := "RSEIA art. 26" },
  { source := .pertinenciaRequested, event := .pertinenciaMustEnter, actor := .sea,
    target := .toBeFiled, legalSource := "RSEIA art. 26" },
  { source := .pertinenciaRequested, event := .pertinenciaNeedNotEnter, actor := .sea,
    target := .notRequired, legalSource := "RSEIA art. 26" },
  { source := .idea, event := .assessListed, actor := .titular, target := .toBeFiled,
    legalSource := "Ley 19.300 art. 10; RSEIA arts. 2 g, 3" },
  { source := .idea, event := .assessNotListed, actor := .titular, target := .notRequired,
    legalSource := "Ley 19.300 art. 10; RSEIA art. 3" },
  { source := .notRequired, event := .enterVoluntarily, actor := .titular, target := .toBeFiled,
    legalSource := "Ley 19.300 art. 9" },
  { source := .notRequired, event := .stayOutside, actor := .titular, target := .outsideSeia,
    legalSource := "Ley 19.300 art. 9" },
  { source := .notRequired, event := .smaRequiresEntry, actor := .sma, target := .toBeFiled,
    legalSource := "LOSMA art. 3 i-k" },
  { source := .outsideSeia, event := .smaRequiresEntry, actor := .sma, target := .toBeFiled,
    legalSource := "LOSMA art. 3 i-k" },
  { source := .outsideSeia, event := .enterVoluntarily, actor := .titular, target := .toBeFiled,
    legalSource := "Ley 19.300 art. 9" },
  { source := .toBeFiled, event := .fileDia, actor := .titular, target := .filed,
    legalSource := "Ley 19.300 arts. 11, 18; RSEIA arts. 19, 107", guard := some "no_art_11_effect" },
  { source := .toBeFiled, event := .fileEia, actor := .titular, target := .filed,
    legalSource := "Ley 19.300 art. 11; RSEIA arts. 18, 107" }
]

end Seia
