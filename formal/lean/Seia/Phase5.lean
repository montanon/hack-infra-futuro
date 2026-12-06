import Seia.Kernel

/-!
# Phase 5: the life of the RCA and enforcement (process-map.md, "Phase 5")

Execution starts from a firm favourable RCA or a deemed approval. The proponent reports the first
act of execution to the SMA. Facts the app passes:
- `within_5_anos_of_notification`, and its complement `five_anos_without_execution`
  (Ley 19.300 art. 25 ter);
- `grave_repeated_infringements` (LOSMA art. 3 l);
- `revision_grounds`: monitored variables changed substantially or did not occur, a
  non-significant impact became significant, or climate change varied them (art. 25 quinquies);
- `revision_hearing_held`: the hearing, the agency reports and public information (RSEIA art. 74);
- `actor_directly_affected`, computed for the acting party;
- `tribunal_authorised` (Ley 20.600 art. 17 N° 4);
- `infringement_found`, `within_3_anos_of_offence` (LOSMA art. 37);
- `within_10_dias_of_charges` and `programme_not_barred` (LOSMA art. 42);
- `class_grave_or_gravisima` (LOSMA arts. 36, 39);
- `within_15_dias_habiles_of_sanction`, `within_5_dias_habiles_of_sanction`, `sanction_is_fine`
  (the 25% discount applies to a fine only) and `court_period_lapsed` (LOSMA art. 56).

Inferred, because the corpus is silent:
- that the SMA's provisional measure is a suspension of the RCA, and when it ends;
- that the case returns to execution once a sanction is paid, firm or ruled on;
- what follows a rejected compliance programme or a consulta not approved.

Not modelled here:
- execution while an appeal is pending;
- a modification, which re-enters at phase 0 as a new filing;
- the art. 20 appeal of a revisión decision;
- the reposición against a sanction (LOSMA art. 55);
- contesting a verified lapse: once the SMA verifies it, the SEA's declaration is the only way on;
- charges against a project not yet executing.
-/
namespace Seia

private def row (s : State) (e : Event) (a : Actor) (t : State) (src : String)
    (guards : List String := []) (inferred := false) : Transition :=
  { source := s, event := e, actor := a, target := t, legalSource := src, guards, inferred }

/-- Where execution can start: a firm favourable RCA, or a deemed approval. -/
def awaitingExecution : List State := [.rcaFirmFavourable, .deemedApproved]

def lapseSource : String := "Ley 19.300 art. 25 ter; RSEIA art. 73; LOSMA art. 3 l"
def revisionSource : String := "Ley 19.300 art. 25 quinquies; RSEIA art. 74"

def phase5 : List Transition :=
  -- execution, or caducidad: the SMA verifies the lapse and requires the SEA to declare it
  (awaitingExecution.flatMap fun s =>
    [row s .reportExecutionStart .titular .executing "Ley 19.300 art. 25 ter; RSEIA art. 73"
       ["within_5_anos_of_notification"],
     row s .requireLapseDeclaration .sma .lapseVerified lapseSource ["five_anos_without_execution"]]) ++
  [row .executing .requireLapseDeclaration .sma .lapseVerified "LOSMA art. 3 l"
     ["grave_repeated_infringements"],
   row .lapseVerified .declareLapse .sea .rcaLapsed lapseSource,
   -- revisión, only while the project is being executed
   row .executing .requestRevision .sea .revisionUnderway revisionSource ["revision_grounds"],
   row .executing .requestRevision .titular .revisionUnderway revisionSource ["revision_grounds"],
   row .executing .requestRevision .sma .revisionUnderway revisionSource ["revision_grounds"],
   row .executing .requestRevision .citizen .revisionUnderway revisionSource
     ["revision_grounds", "actor_directly_affected"],
   row .revisionUnderway .decideRevision .sea .executing revisionSource ["revision_hearing_held"],
   -- inspection and provisional suspension
   row .executing .inspect .sma .executing "LOSMA arts. 24-26",
   row .executing .orderProvisionalSuspension .sma .provisionallySuspended "Ley 20.600 art. 17 N° 4"
     ["tribunal_authorised"] (inferred := true),
   row .provisionallySuspended .liftProvisionalSuspension .sma .executing "Ley 20.600 art. 17 N° 4"
     (inferred := true),
   -- the sanction procedure
   row .executing .formulateCharges .sma .sanctionProcedure "LOSMA arts. 36, 37"
     ["infringement_found", "within_3_anos_of_offence"],
   row .sanctionProcedure .fileComplianceProgramme .titular .programmeFiled "LOSMA art. 42"
     ["within_10_dias_of_charges", "programme_not_barred"],
   row .programmeFiled .approveComplianceProgramme .sma .programmeRunning "LOSMA art. 42",
   row .programmeFiled .rejectComplianceProgramme .sma .sanctionProcedure "LOSMA art. 42"
     (inferred := true),
   row .programmeRunning .declareProgrammeMet .sma .executing "LOSMA art. 42",
   row .programmeRunning .declareProgrammeBreached .sma .sanctionProcedure "LOSMA art. 42",
   row .sanctionProcedure .imposeWarningOrFine .sma .sanctionImposed "LOSMA arts. 38, 39",
   row .sanctionProcedure .orderClosure .sma .closureInConsulta
     "LOSMA arts. 38, 39; Ley 20.600 art. 17 N° 4" ["class_grave_or_gravisima"],
   row .sanctionProcedure .revokeRca .sma .revocationInConsulta
     "LOSMA arts. 38, 39; Ley 20.600 art. 17 N° 4" ["class_grave_or_gravisima"],
   -- closure and revocation always go to the Tribunal in consulta
   row .closureInConsulta .consultaApproves .court .sanctionImposed "Ley 20.600 art. 17 N° 4",
   row .revocationInConsulta .consultaApproves .court .rcaRevoked "Ley 20.600 art. 17 N° 4",
   row .closureInConsulta .consultaRejects .court .sanctionProcedure "Ley 20.600 art. 17 N° 4"
     (inferred := true),
   row .revocationInConsulta .consultaRejects .court .sanctionProcedure "Ley 20.600 art. 17 N° 4"
     (inferred := true),
   -- the sanctioned party claims, pays with the discount, or the sanction becomes firm
   row .sanctionImposed .claimAgainstSma .titular .sanctionChallenged "LOSMA art. 56"
     ["within_15_dias_habiles_of_sanction"],
   row .sanctionImposed .payFineWithDiscount .titular .executing "LOSMA art. 56"
     ["within_5_dias_habiles_of_sanction", "sanction_is_fine"] (inferred := true),
   row .sanctionImposed .becomesFirm .clock .executing "LOSMA art. 56" ["court_period_lapsed"]
     (inferred := true),
   row .sanctionChallenged .tribunalUpholdsSanction .court .executing "LOSMA art. 56"
     (inferred := true),
   row .sanctionChallenged .tribunalAnnulsSanction .court .executing "LOSMA art. 56"
     (inferred := true)]

end Seia
