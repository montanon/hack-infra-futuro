import Seia.Kernel

/-!
# Phase 3: qualification (process-map.md, "Phase 3 · Qualification")

From the ICE the Comisión de Evaluación (one region) or the Director Ejecutivo (interregional)
decides, only on the ICE (Ley 19.300 art. 9 bis); the RCA follows within 10 días of the vote
(RSEIA art. 59). Both are the `sea` actor. Facts the app passes: `permit_period_lapsed` (E 15 /
D 10 días), `art_161_pronouncement`, `decision_period_lapsed`, `denuncia_plus_5_dias` (5 días
since the denuncia, Ley 19.880 art. 64) and its complement `within_5_dias_of_denuncia`,
`pas_requested`, `pas_environmental_only` (RSEIA arts. 111-130), `pas_mixed` (arts. 131-160),
`rca_not_suspended` (no injunction or suspension in force), `reversal_in_effect` (before a court:
the decision under review is not a reversal still short of firmness, Ley 19.300 art. 20 e; the
app reads it from the log, since a case sued from `reversedTo*` reaches the same court states).

A favourable RCA "with conditions" is its own event, so the log keeps it; the state is the same.
The corpus says nothing on challenging a deemed approval: `deemedApproved` has no appeal rows.
-/
namespace Seia

/-- States where the qualification is still open. -/
def qualifying : List State := [.iceIssued, .delayDenounced]

/-- A favourable RCA in any stage of review, and the deemed approval (the direction of the case,
whether or not that RCA is in force). -/
def favourable : List State :=
  [.rcaFavourable, .reclamacionOnFavourable, .decidedOnFavourable, .tribunalOnFavourable,
   .sentencedOnFavourable, .annulledOnFavourable, .cassationOnFavourable,
   .cassationOnAnnulmentFavourable, .reversedToFavourable, .rcaFirmFavourable, .deemedApproved]

/-- An unfavourable RCA in any stage of review. -/
def unfavourable : List State :=
  [.rcaUnfavourable, .reclamacionOnUnfavourable, .decidedOnUnfavourable, .tribunalOnUnfavourable,
   .sentencedOnUnfavourable, .annulledOnUnfavourable, .cassationOnUnfavourable,
   .cassationOnAnnulmentUnfavourable, .reversedToUnfavourable, .rcaFirmUnfavourable]

/-- States in which a favourable RCA is in force: from notification, appeals do not hold it
back (Ley 19.880 arts. 51, 57); not once annulled, and not a reversal still within the court
deadline (Ley 19.300 art. 20 e). Phase 5 (HIF-17) starts from these. -/
def inForceFavourable : List State :=
  [.rcaFavourable, .reclamacionOnFavourable, .decidedOnFavourable, .tribunalOnFavourable,
   .sentencedOnFavourable, .cassationOnFavourable, .rcaFirmFavourable, .deemedApproved, .executing]

/-- The court states: in force only if the case did not reach the court from a reversal. -/
def beforeTheCourts : List State :=
  [.tribunalOnFavourable, .sentencedOnFavourable, .cassationOnFavourable,
   .tribunalOnUnfavourable, .sentencedOnUnfavourable, .cassationOnUnfavourable]

/-- The guards for acting on an RCA in force in state `s`. -/
def inForceGuards (s : State) : List String :=
  ["rca_not_suspended"] ++ (if beforeTheCourts.contains s then ["reversal_in_effect"] else [])

/-- The same for an unfavourable RCA, under which agencies must deny the related permits. -/
def inForceUnfavourable : List State :=
  [.rcaUnfavourable, .reclamacionOnUnfavourable, .decidedOnUnfavourable, .tribunalOnUnfavourable,
   .sentencedOnUnfavourable, .cassationOnUnfavourable, .rcaFirmUnfavourable]

/-- The SEA decides from the ICE, or after a denuncia while the 5 días have not run. -/
def qualifyGuards (s : State) : List String :=
  if s == .delayDenounced then ["within_5_dias_of_denuncia"] else []

def phase3 : List Transition :=
  (qualifying.map fun s =>
    { source := s, event := .qualifyFavourably, actor := .sea, target := .rcaFavourable,
      legalSource := "Ley 19.300 art. 9 bis; RSEIA art. 59", guards := qualifyGuards s }) ++
  (qualifying.map fun s =>
    { source := s, event := .qualifyWithConditions, actor := .sea, target := .rcaFavourable,
      legalSource := "Ley 19.300 art. 9 bis; RSEIA art. 59", guards := qualifyGuards s }) ++
  (qualifying.map fun s =>
    { source := s, event := .qualifyUnfavourably, actor := .sea, target := .rcaUnfavourable,
      legalSource := "Ley 19.300 art. 9 bis; RSEIA art. 59", guards := qualifyGuards s }) ++
  [
  -- the decision is blocked by a missing sectoral permit
  { source := .iceIssued, event := .requireSectoralPermit, actor := .sea, target := .awaitingPermit,
    legalSource := "Ley 19.300 arts. 15, 18" },
  { source := .awaitingPermit, event := .issueRequiredPermit, actor := .oaeca, target := .iceIssued,
    legalSource := "Ley 19.300 arts. 15, 18; RSEIA arts. 46, 58" },
  { source := .awaitingPermit, event := .permitDeemedGranted, actor := .clock, target := .iceIssued,
    legalSource := "Ley 19.300 arts. 15, 18; RSEIA arts. 46, 58; Ley 21.770 art. 4 a",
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
  -- HIF-116: an EIA's ICE goes to the agencies for "visación final" when it is published, at
  -- most 4 días; a visación, a reasoned refusal or silence never blocks the vote (RSEIA art. 44).
  -- A DIA's ICE has none (art. 56).
  stays [.iceIssued, .awaitingPermit, .delayDenounced] .visaIce .oaeca "RSEIA art. 44" ["is_eia"] ++
  ([.iceIssued, .awaitingPermit, .delayDenounced].map fun s =>
    { source := s, event := .withdraw, actor := .titular, target := .withdrawn,
      legalSource := "Ley 19.880 art. 42" }) ++
  -- permits after the RCA (pas-permits.md): the two regimes of Ley 21.770 art. 4 a
  (inForceFavourable.flatMap fun s =>
    stays [s] .grantPasEnvironmental .oaeca "Ley 21.770 art. 4 a; RSEIA art. 108"
      (["pas_requested", "pas_environmental_only"] ++ inForceGuards s) ++
    stays [s] .grantPasMixed .oaeca "Ley 21.770 art. 4 a; RSEIA art. 108"
      (["pas_requested", "pas_mixed"] ++ inForceGuards s)) ++
  (inForceUnfavourable.flatMap fun s =>
    stays [s] .denyRelatedPermits .oaeca "Ley 19.300 art. 24; RSEIA art. 108" (inForceGuards s))

end Seia
