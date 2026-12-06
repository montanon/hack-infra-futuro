import Seia.Kernel

/-!
# Phase 4: appeals and courts (Ley 19.300 art. 20 as replaced by Ley 21.850; Ley 20.600)

The RCA takes effect when notified and appeals do not hold it back, so every state carries the
direction of the RCA under review (`Favourable` / `Unfavourable`); a reclamación upheld by
reversal flips it. Only the current regime is modelled (reforms.md: Ley 21.850 has no
transitional rule for pending cases).

Facts the app passes. Those named `actor_*` are about the party firing the event, not the case:
the app computes them for that person (HIF-20). `within_reclamacion_period` (30 días),
`actor_has_standing` (Ley 19.880 art. 21, or a PAC observer on their own observations),
`is_dia` / `is_eia`, `decision_period_lapsed` (D 30 / E 60 días fatal), `decision_requested`,
`reclamacion_period_lapsed`, `actor_filed_reclamacion` (Ley 20.600 art. 18 N° 5),
`within_court_period` (20 días), `court_period_lapsed`, `within_interlocutory_period` (10 días),
`injunction_within_6_months` (Ley 20.600 art. 24), `within_casacion_period`,
`casacion_period_lapsed`.

A reversal takes effect only once the court deadline has passed (art. 20 e): it lands in
`reversedTo*`, where no permit is granted or denied on it yet.

Where the corpus is silent, the row is `inferred`: the casación term and when a sentence becomes
firm, what follows an annulment, and what follows a quashed sentence.
-/
namespace Seia

/-- The states of one direction of the RCA through review. -/
structure Track where
  rca : State
  reclamacion : State
  decided : State
  tribunal : State
  sentenced : State
  annulled : State
  cassation : State
  cassationOnAnnulment : State
  reversed : State
  firm : State

def favourableTrack : Track :=
  { rca := .rcaFavourable, reclamacion := .reclamacionOnFavourable, decided := .decidedOnFavourable,
    tribunal := .tribunalOnFavourable, sentenced := .sentencedOnFavourable,
    annulled := .annulledOnFavourable, cassation := .cassationOnFavourable,
    cassationOnAnnulment := .cassationOnAnnulmentFavourable, reversed := .reversedToFavourable,
    firm := .rcaFirmFavourable }

def unfavourableTrack : Track :=
  { rca := .rcaUnfavourable, reclamacion := .reclamacionOnUnfavourable,
    decided := .decidedOnUnfavourable, tribunal := .tribunalOnUnfavourable,
    sentenced := .sentencedOnUnfavourable, annulled := .annulledOnUnfavourable,
    cassation := .cassationOnUnfavourable, cassationOnAnnulment := .cassationOnAnnulmentUnfavourable,
    reversed := .reversedToUnfavourable, firm := .rcaFirmUnfavourable }

/-- The parties who may challenge: the proponent, and third parties with standing. -/
def challengers (s : State) (e : Event) (t : State) (src : String) (guards : List String) :
    List Transition :=
  [{ source := s, event := e, actor := .titular, target := t, legalSource := src, guards },
   { source := s, event := e, actor := .citizen, target := t, legalSource := src,
     guards := guards ++ ["actor_has_standing"] }]

/-- The body that decides the reclamación: the Director Ejecutivo for a DIA (30 días), the
Comité de Ministros for an EIA (60 días). -/
def appealBody (s : State) (e : Event) (t : State) : List Transition :=
  [{ source := s, event := e, actor := .sea, target := t,
     legalSource := "Ley 19.300 art. 20 (Ley 21.850)", guards := ["is_dia"] },
   { source := s, event := e, actor := .ministers, target := t,
     legalSource := "Ley 19.300 art. 20 (Ley 21.850)", guards := ["is_eia"] }]

def review (k other : Track) : List Transition :=
  -- reclamación within 30 días, all recursos decided in one act
  challengers k.rca .fileReclamacion k.reclamacion
    "Ley 19.300 arts. 20, 29, 30 bis (Ley 21.850)" ["within_reclamacion_period"] ++
  challengers k.reclamacion .fileReclamacion k.reclamacion
    "Ley 19.300 art. 20 d (Ley 21.850)" ["within_reclamacion_period"] ++
  [{ source := k.rca, event := .becomesFirm, actor := .clock, target := k.firm,
     legalSource := "Ley 19.300 arts. 20, 25", guards := ["reclamacion_period_lapsed"] }] ++
  -- the four outcomes
  appealBody k.reclamacion .rejectReclamacion k.decided ++
  appealBody k.reclamacion .upholdReclamacionModifying k.decided ++
  appealBody k.reclamacion .upholdReclamacionReversing other.reversed ++
  [{ source := k.reclamacion, event := .deemedRejection, actor := .clock, target := k.decided,
     legalSource := "Ley 19.300 art. 20 g (Ley 21.850)",
     guards := ["law_from_21850", "decision_period_lapsed", "decision_requested"] }] ++
  -- the Tribunal Ambiental, 20 días, only those who filed the reclamación
  ([k.decided, k.reversed].flatMap fun d =>
    challengers d .sueInTribunal k.tribunal
      "Ley 19.300 art. 20 e; Ley 20.600 arts. 17 N° 5, 6, 18 N° 5"
      ["actor_filed_reclamacion", "within_court_period"] ++
    [{ source := d, event := .becomesFirm, actor := .clock, target := k.firm,
       legalSource := "Ley 19.300 art. 20 e", guards := ["court_period_lapsed"] }]) ++
  [
   { source := k.tribunal, event := .tribunalConfirms, actor := .court, target := k.sentenced,
     legalSource := "Ley 20.600 arts. 17 N° 5, 30" },
   { source := k.tribunal, event := .tribunalAnnuls, actor := .court, target := k.annulled,
     legalSource := "Ley 20.600 art. 30" }] ++
  stays [k.tribunal] .grantInjunction .court "Ley 20.600 art. 24 (Ley 21.850)"
    ["injunction_within_6_months"] ++
  -- interlocutory rulings go to the Corte de Apelaciones; the case stays before the Tribunal
  challengers k.tribunal .appealInterlocutory k.tribunal "Ley 20.600 art. 26"
    ["within_interlocutory_period"] ++
  stays [k.tribunal] .courtOfAppealsRules .court "Ley 20.600 art. 26" ++
  -- casación to the Corte Suprema against the sentencia definitiva
  challengers k.sentenced .fileCasacion k.cassation "Ley 20.600 art. 26" ["within_casacion_period"] ++
  challengers k.annulled .fileCasacion k.cassationOnAnnulment "Ley 20.600 art. 26"
    ["within_casacion_period"] ++
  -- The corpus gives the casación route, not its term nor when a sentence becomes firm.
  [{ source := k.sentenced, event := .becomesFirm, actor := .clock, target := k.firm,
     legalSource := "Ley 20.600 art. 26", guards := ["casacion_period_lapsed"], inferred := true },
   { source := k.cassation, event := .supremeCourtRejectsCasacion, actor := .court, target := k.firm,
     legalSource := "Ley 20.600 art. 26", inferred := true },
   -- The corpus does not say what follows an annulment: the Tribunal annuls the decision under
   -- art. 20 (Ley 20.600 art. 17 N° 5) and may not replace it (art. 30), so the reclamación is
   -- decided again.
   { source := k.annulled, event := .reopenAfterAnnulment, actor := .sea, target := k.reclamacion,
     legalSource := "Ley 20.600 arts. 17 N° 5, 30", guards := ["casacion_period_lapsed"],
     inferred := true },
   { source := k.cassationOnAnnulment, event := .supremeCourtRejectsCasacion, actor := .court,
     target := k.reclamacion, legalSource := "Ley 20.600 arts. 26, 30", inferred := true },
   { source := k.cassation, event := .supremeCourtUpholdsCasacion, actor := .court,
     target := k.tribunal, legalSource := "Ley 20.600 art. 26", inferred := true },
   { source := k.cassationOnAnnulment, event := .supremeCourtUpholdsCasacion, actor := .court,
     target := k.tribunal, legalSource := "Ley 20.600 art. 26", inferred := true }]

def phase4 : List Transition :=
  review favourableTrack unfavourableTrack ++ review unfavourableTrack favourableTrack ++
  -- a new filing once the unfavourable RCA is firm
  [{ source := .rcaFirmUnfavourable, event := .fileAnew, actor := .titular, target := .toBeFiled,
     legalSource := "Ley 19.300 art. 21" }]

end Seia
