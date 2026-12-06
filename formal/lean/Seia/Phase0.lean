import Seia.Kernel

/-! # Phase 0: before filing (process-map.md, "0 · Before filing") -/
namespace Seia

/-- States from which an authority can send a project into the SEIA. -/
def notYetFiled : List State := [.idea, .pertinenciaRequested, .notRequired, .outsideSeia]

/-- An authority sends the project in from any state before filing. -/
def sentIn (e : Event) (a : Actor) (src : String) (inferred := false) : List Transition :=
  notYetFiled.map fun s =>
    { source := s, event := e, actor := a, target := .toBeFiled, legalSource := src, inferred }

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
  { source := .outsideSeia, event := .enterVoluntarily, actor := .titular, target := .toBeFiled,
    legalSource := "Ley 19.300 art. 9" },
  { source := .notRequired, event := .stayOutside, actor := .titular, target := .outsideSeia,
    legalSource := "Ley 19.300 art. 9" },
  { source := .toBeFiled, event := .fileDia, actor := .titular, target := .filed,
    legalSource := "Ley 19.300 arts. 11, 18; RSEIA arts. 19, 107", guards := ["no_art_11_effect"] },
  { source := .toBeFiled, event := .fileEia, actor := .titular, target := .filed,
    legalSource := "Ley 19.300 art. 11; RSEIA arts. 18, 107" }
] ++
  sentIn .smaRequiresEntry .sma "LOSMA art. 3 i-k" ++
  -- The corpus names this route (process-map.md, phase 0) without an article for the route;
  -- LOSMA art. 42 is the compliance programme itself. The source is the citation only (the UI
  -- shows it in Spanish); notes stay in these comments.
  sentIn .complianceProgrammeSendsIn .sma "LOSMA art. 42" (inferred := true) ++
  -- The corpus names a court ruling as a route in (process-map.md, phase 0) but cites no article.
  sentIn .courtOrdersEntry .court "Sentencia judicial" (inferred := true)

end Seia
