import Seia.Kernel

/-!
# Phase 3: qualification (process-map.md, "Phase 3 · Qualification")

From the ICE the Comisión de Evaluación (one region) or the Director Ejecutivo (interregional)
decides, only on the ICE (Ley 19.300 art. 9 bis); the RCA follows within 10 días of the vote
(RSEIA art. 59). Both are the `sea` actor. Facts the app passes: `permit_period_lapsed` (E 15 /
D 10 días), `art_161_pronouncement`, `decision_period_lapsed`, `denuncia_plus_5_dias` (5 días
since the denuncia, Ley 19.880 art. 64), `pas_requested`, `pas_environmental_only` (RSEIA arts.
111-130), `pas_mixed` (arts. 131-160).
-/
namespace Seia

/-- States where the qualification is still open. -/
def qualifying : List State := [.iceIssued, .delayDenounced]

/-- A favourable RCA in any stage of review, and the deemed approval. -/
def favourable : List State :=
  [.rcaFavourable, .reclamacionOnFavourable, .decidedOnFavourable, .tribunalOnFavourable,
   .sentencedOnFavourable, .annulledOnFavourable, .cassationOnFavourable,
   .cassationOnAnnulmentFavourable, .rcaFirmFavourable, .deemedApproved]

/-- An unfavourable RCA in any stage of review. -/
def unfavourable : List State :=
  [.rcaUnfavourable, .reclamacionOnUnfavourable, .decidedOnUnfavourable, .tribunalOnUnfavourable,
   .sentencedOnUnfavourable, .annulledOnUnfavourable, .cassationOnUnfavourable,
   .cassationOnAnnulmentUnfavourable, .rcaFirmUnfavourable]

def phase3 : List Transition :=
  (qualifying.map fun s =>
    { source := s, event := .qualifyFavourably, actor := .sea, target := .rcaFavourable,
      legalSource := "Ley 19.300 art. 9 bis; RSEIA art. 59" }) ++
  (qualifying.map fun s =>
    { source := s, event := .qualifyWithConditions, actor := .sea, target := .rcaFavourable,
      legalSource := "Ley 19.300 art. 9 bis; RSEIA art. 59" }) ++
  (qualifying.map fun s =>
    { source := s, event := .qualifyUnfavourably, actor := .sea, target := .rcaUnfavourable,
      legalSource := "Ley 19.300 art. 9 bis; RSEIA art. 59" }) ++
  [
  -- the decision is blocked by a missing sectoral permit
  { source := .iceIssued, event := .requireSectoralPermit, actor := .sea, target := .awaitingPermit,
    legalSource := "Ley 19.300 arts. 15, 18" },
  { source := .awaitingPermit, event := .issueRequiredPermit, actor := .oaeca, target := .iceIssued,
    legalSource := "Ley 19.300 arts. 15, 18; RSEIA arts. 46, 58" },
  { source := .awaitingPermit, event := .permitDeemedGranted, actor := .clock, target := .iceIssued,
    legalSource := "Ley 19.300 arts. 15, 18; Ley 21.770 art. 4 a",
    guards := ["permit_period_lapsed"] },
  -- no deemed grant for the art. 161 pronouncement: the decision goes ahead without it
  { source := .awaitingPermit, event := .proceedWithoutPronouncement, actor := .sea,
    target := .iceIssued, legalSource := "RSEIA arts. 46, 58",
    guards := ["art_161_pronouncement", "permit_period_lapsed"] },
  -- positive silence
  { source := .iceIssued, event := .denounceDelay, actor := .titular, target := .delayDenounced,
    legalSource := "Ley 19.880 art. 64; Ley 19.300 art. 19 bis", guards := ["decision_period_lapsed"] },
  { source := .delayDenounced, event := .certifyDeemedApproval, actor := .sea,
    target := .deemedApproved, legalSource := "Ley 19.880 art. 64; Ley 19.300 art. 19 bis; RSEIA art. 66",
    guards := ["denuncia_plus_5_dias"] }
  ] ++
  ([.iceIssued, .awaitingPermit, .delayDenounced].map fun s =>
    { source := s, event := .withdraw, actor := .titular, target := .withdrawn,
      legalSource := "Ley 19.880 art. 42" }) ++
  -- permits after the RCA (pas-permits.md): the two regimes of Ley 21.770 art. 4 a
  stays favourable .grantPasEnvironmental .oaeca "Ley 21.770 art. 4 a; RSEIA art. 108"
    ["pas_requested", "pas_environmental_only"] ++
  stays favourable .grantPasMixed .oaeca "Ley 21.770 art. 4 a; RSEIA art. 108"
    ["pas_requested", "pas_mixed"] ++
  stays unfavourable .denyRelatedPermits .oaeca "Ley 19.300 art. 24; RSEIA art. 108"

end Seia
