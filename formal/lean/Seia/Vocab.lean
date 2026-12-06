/-!
# SEIA kernel vocabulary (ADR-0018)

The states, events and actors of the whole SEIA. Shared by every phase module: add
constructors here, keep each list in `all` complete (the theorems below check it), and give
each a Python name. Rules live in the phase modules, never here. Parallel phase work: one
owner (the swarm planner, or the first PR) adds the constructors every phase needs, before
the phase modules are written, so the phase PRs do not conflict here.
-/
namespace Seia

/-- Who can fire an event. -/
inductive Actor where
  | titular   -- the proponent
  | sea       -- SEA: Director Regional or Ejecutivo, Comisión de Evaluación
  | sma       -- Superintendencia del Medio Ambiente
  | oaeca     -- agencies with environmental competence, GORE, municipalities
  | citizen   -- citizens and organisations
  | court     -- Tribunal Ambiental and the higher courts
  | ministers -- Comité de Ministros (Ley 19.300 art. 20)
  | clock     -- a legal period lapses with no act. System-only: the app fires it from its own
            -- clock (HIF-18), never on a request's say-so (HIF-20)
  deriving DecidableEq, Repr, Inhabited

/-- Where a case is. Phases follow process-map.md. -/
inductive State where
  -- phase 0: before filing
  | idea | pertinenciaRequested | notRequired | outsideSeia | toBeFiled
  -- phase 1: filing and admission
  | filed | inadmissible
  -- phase 2: evaluation
  | admitted | awaitingAdenda | adendaReview | newParticipationRound
  | earlyTerminated | reposicionPending | returned | withdrawn
  -- phase 3: qualification (iceIssued is its entry)
  | iceIssued
  | awaitingPermit | delayDenounced | rcaFavourable | rcaUnfavourable
  -- phase 4: appeals and courts, one state per direction of the RCA under review
  | reclamacionOnFavourable | reclamacionOnUnfavourable | decidedOnFavourable
  | decidedOnUnfavourable | tribunalOnFavourable | tribunalOnUnfavourable
  | sentencedOnFavourable | sentencedOnUnfavourable | annulledOnFavourable
  | annulledOnUnfavourable | cassationOnFavourable | cassationOnUnfavourable
  | cassationOnAnnulmentFavourable | cassationOnAnnulmentUnfavourable
  | reversedToFavourable | reversedToUnfavourable
  | rcaFirmUnfavourable
  -- boundary with phase 5
  | rcaFirmFavourable | deemedApproved
  -- phase 5: the life of the RCA, caducidad, revisión, SMA enforcement
  | executing | lapseVerified | rcaLapsed | revisionUnderway | provisionallySuspended | sanctionProcedure | programmeFiled
  | programmeRunning | sanctionImposed | sanctionChallenged | closureInConsulta | revocationInConsulta | rcaRevoked
  deriving DecidableEq, Repr, Inhabited

/-- What happens to a case. -/
inductive Event where
  -- phase 0
  | requestPertinencia | pertinenciaMustEnter | pertinenciaNeedNotEnter
  | assessListed | assessNotListed | enterVoluntarily | stayOutside | smaRequiresEntry
  | complianceProgrammeSendsIn | courtOrdersEntry
  | fileDia | fileEia
  -- phase 1
  | requestUrgency | declareSpecialRegime
  | admit | declareInadmissible | publishExtract | publishDiaList | publishRadioNotices
  -- phase 2
  | agencyReport | notifySmaOfPas | visaIce | pacPeriodEnds
  | requestPac | openPac | closePac | openPcpi | closePcpi | holdIndigenousMeetings
  | issueIcsara | fileAdenda | adendaLapsed
  | openNewParticipationRound | closeNewParticipationRound
  | terminateEarly | fileReposicion | upholdReposicion | rejectReposicion | terminationFirm
  | withdraw | issueIce
  -- phase 3
  | requireSectoralPermit | issueRequiredPermit | permitDeemedGranted
  | proceedWithoutPronouncement | qualifyFavourably | qualifyWithConditions
  | qualifyUnfavourably | denounceDelay | certifyDeemedApproval | grantPasEnvironmental
  | grantPasMixed | denyRelatedPermits
  -- phase 4
  | fileReclamacion | becomesFirm | rejectReclamacion | upholdReclamacionModifying
  | upholdReclamacionReversing | deemedRejection | sueInTribunal | tribunalConfirms
  | tribunalAnnuls | grantInjunction | appealInterlocutory | fileCasacion
  | supremeCourtRejectsCasacion | supremeCourtUpholdsCasacion | fileAnew
  | courtOfAppealsRules | reopenAfterAnnulment
  -- recursos under Ley 19.880 (Recursos)
  | requestInvalidacion | openInvalidacion | rejectInvalidacion | sueOnInvalidacion
  -- phase 5
  | reportExecutionStart | requireLapseDeclaration | declareLapse | requestRevision | decideRevision | inspect | orderProvisionalSuspension | liftProvisionalSuspension
  | formulateCharges | fileComplianceProgramme | approveComplianceProgramme | rejectComplianceProgramme | declareProgrammeMet | declareProgrammeBreached | imposeWarningOrFine | orderClosure
  | revokeRca | consultaApproves | consultaRejects | claimAgainstSma | payFineWithDiscount | tribunalUpholdsSanction | tribunalAnnulsSanction
  deriving DecidableEq, Repr, Inhabited

def Actor.all : List Actor := [.titular, .sea, .sma, .oaeca, .citizen, .court, .ministers, .clock]

def State.all : List State :=
  [.idea, .pertinenciaRequested, .notRequired, .outsideSeia, .toBeFiled,
   .filed, .inadmissible,
   .admitted, .awaitingAdenda, .adendaReview, .newParticipationRound,
   .earlyTerminated, .reposicionPending, .returned, .withdrawn,
   .iceIssued, .awaitingPermit, .delayDenounced, .rcaFavourable, .rcaUnfavourable, .reclamacionOnFavourable, .reclamacionOnUnfavourable, .decidedOnFavourable, .decidedOnUnfavourable, .tribunalOnFavourable, .tribunalOnUnfavourable, .sentencedOnFavourable, .sentencedOnUnfavourable, .annulledOnFavourable, .annulledOnUnfavourable, .cassationOnFavourable, .cassationOnUnfavourable, .cassationOnAnnulmentFavourable, .cassationOnAnnulmentUnfavourable, .reversedToFavourable, .reversedToUnfavourable, .rcaFirmUnfavourable, .rcaFirmFavourable, .deemedApproved,
   .executing, .lapseVerified, .rcaLapsed, .revisionUnderway, .provisionallySuspended, .sanctionProcedure, .programmeFiled, .programmeRunning, .sanctionImposed, .sanctionChallenged, .closureInConsulta, .revocationInConsulta, .rcaRevoked]

def Event.all : List Event :=
  [.requestPertinencia, .pertinenciaMustEnter, .pertinenciaNeedNotEnter,
   .assessListed, .assessNotListed, .enterVoluntarily, .stayOutside, .smaRequiresEntry,
   .complianceProgrammeSendsIn, .courtOrdersEntry,
   .fileDia, .fileEia, .requestUrgency, .declareSpecialRegime,
   .admit, .declareInadmissible, .publishExtract, .publishDiaList, .publishRadioNotices,
   .agencyReport, .notifySmaOfPas, .visaIce, .pacPeriodEnds,
   .requestPac, .openPac, .closePac, .openPcpi, .closePcpi, .holdIndigenousMeetings,
   .issueIcsara, .fileAdenda, .adendaLapsed,
   .openNewParticipationRound, .closeNewParticipationRound,
   .terminateEarly, .fileReposicion, .upholdReposicion, .rejectReposicion, .terminationFirm,
   .withdraw, .issueIce,
   .requireSectoralPermit, .issueRequiredPermit, .permitDeemedGranted, .proceedWithoutPronouncement, .qualifyFavourably, .qualifyWithConditions, .qualifyUnfavourably, .denounceDelay, .certifyDeemedApproval, .grantPasEnvironmental, .grantPasMixed, .denyRelatedPermits, .fileReclamacion, .becomesFirm, .rejectReclamacion, .upholdReclamacionModifying, .upholdReclamacionReversing, .deemedRejection, .sueInTribunal, .tribunalConfirms, .tribunalAnnuls, .grantInjunction, .appealInterlocutory, .fileCasacion, .supremeCourtRejectsCasacion, .supremeCourtUpholdsCasacion, .fileAnew, .courtOfAppealsRules, .reopenAfterAnnulment, .requestInvalidacion, .openInvalidacion, .rejectInvalidacion, .sueOnInvalidacion,
   .reportExecutionStart, .requireLapseDeclaration, .declareLapse, .requestRevision, .decideRevision, .inspect, .orderProvisionalSuspension, .liftProvisionalSuspension, .formulateCharges, .fileComplianceProgramme, .approveComplianceProgramme, .rejectComplianceProgramme, .declareProgrammeMet, .declareProgrammeBreached, .imposeWarningOrFine, .orderClosure, .revokeRca, .consultaApproves, .consultaRejects, .claimAgainstSma, .payFineWithDiscount, .tribunalUpholdsSanction, .tribunalAnnulsSanction]

/-- The Python enum value (snake case); the member name is its upper case. -/
def Actor.py : Actor → String
  | .titular => "titular" | .sea => "sea" | .sma => "sma" | .oaeca => "oaeca"
  | .citizen => "citizen" | .court => "court" | .ministers => "ministers" | .clock => "clock"

def State.py : State → String
  | .idea => "idea" | .pertinenciaRequested => "pertinencia_requested"
  | .notRequired => "not_required" | .outsideSeia => "outside_seia"
  | .toBeFiled => "to_be_filed" | .filed => "filed" | .inadmissible => "inadmissible"
  | .admitted => "admitted" | .awaitingAdenda => "awaiting_adenda"
  | .adendaReview => "adenda_review" | .newParticipationRound => "new_participation_round" | .earlyTerminated => "early_terminated"
  | .reposicionPending => "reposicion_pending" | .returned => "returned"
  | .withdrawn => "withdrawn" | .iceIssued => "ice_issued"
  | .awaitingPermit => "awaiting_permit"
  | .delayDenounced => "delay_denounced"
  | .rcaFavourable => "rca_favourable"
  | .rcaUnfavourable => "rca_unfavourable"
  | .reclamacionOnFavourable => "reclamacion_on_favourable"
  | .reclamacionOnUnfavourable => "reclamacion_on_unfavourable"
  | .decidedOnFavourable => "decided_on_favourable"
  | .decidedOnUnfavourable => "decided_on_unfavourable"
  | .tribunalOnFavourable => "tribunal_on_favourable"
  | .tribunalOnUnfavourable => "tribunal_on_unfavourable"
  | .sentencedOnFavourable => "sentenced_on_favourable"
  | .sentencedOnUnfavourable => "sentenced_on_unfavourable"
  | .annulledOnFavourable => "annulled_on_favourable"
  | .annulledOnUnfavourable => "annulled_on_unfavourable"
  | .cassationOnFavourable => "cassation_on_favourable"
  | .cassationOnUnfavourable => "cassation_on_unfavourable"
  | .cassationOnAnnulmentFavourable => "cassation_on_annulment_favourable"
  | .cassationOnAnnulmentUnfavourable => "cassation_on_annulment_unfavourable"
  | .rcaFirmFavourable => "rca_firm_favourable"
  | .reversedToFavourable => "reversed_to_favourable"
  | .reversedToUnfavourable => "reversed_to_unfavourable"
  | .rcaFirmUnfavourable => "rca_firm_unfavourable"
  | .deemedApproved => "deemed_approved"
  | .executing => "executing"
  | .lapseVerified => "lapse_verified"
  | .rcaLapsed => "rca_lapsed"
  | .revisionUnderway => "revision_underway"
  | .provisionallySuspended => "provisionally_suspended"
  | .sanctionProcedure => "sanction_procedure"
  | .programmeFiled => "programme_filed"
  | .programmeRunning => "programme_running"
  | .sanctionImposed => "sanction_imposed"
  | .sanctionChallenged => "sanction_challenged"
  | .closureInConsulta => "closure_in_consulta"
  | .revocationInConsulta => "revocation_in_consulta"
  | .rcaRevoked => "rca_revoked"

def Event.py : Event → String
  | .requestPertinencia => "request_pertinencia"
  | .pertinenciaMustEnter => "pertinencia_must_enter"
  | .pertinenciaNeedNotEnter => "pertinencia_need_not_enter"
  | .assessListed => "assess_listed" | .assessNotListed => "assess_not_listed"
  | .enterVoluntarily => "enter_voluntarily" | .stayOutside => "stay_outside"
  | .smaRequiresEntry => "sma_requires_entry"
  | .complianceProgrammeSendsIn => "compliance_programme_sends_in"
  | .courtOrdersEntry => "court_orders_entry"
  | .requestUrgency => "request_urgency" | .declareSpecialRegime => "declare_special_regime"
  | .publishRadioNotices => "publish_radio_notices"
  | .openNewParticipationRound => "open_new_participation_round"
  | .closeNewParticipationRound => "close_new_participation_round"
  | .terminationFirm => "termination_firm"
  | .fileDia => "file_dia" | .fileEia => "file_eia"
  | .admit => "admit" | .declareInadmissible => "declare_inadmissible"
  | .publishExtract => "publish_extract" | .publishDiaList => "publish_dia_list"
  | .agencyReport => "agency_report" | .notifySmaOfPas => "notify_sma_of_pas"
  | .requestInvalidacion => "request_invalidacion" | .openInvalidacion => "open_invalidacion"
  | .rejectInvalidacion => "reject_invalidacion" | .sueOnInvalidacion => "sue_on_invalidacion"
  | .visaIce => "visa_ice" | .pacPeriodEnds => "pac_period_ends"
  | .requestPac => "request_pac" | .openPac => "open_pac" | .closePac => "close_pac"
  | .openPcpi => "open_pcpi" | .closePcpi => "close_pcpi"
  | .holdIndigenousMeetings => "hold_indigenous_meetings"
  | .issueIcsara => "issue_icsara" | .fileAdenda => "file_adenda"
  | .adendaLapsed => "adenda_lapsed"
  | .terminateEarly => "terminate_early" | .fileReposicion => "file_reposicion"
  | .upholdReposicion => "uphold_reposicion" | .rejectReposicion => "reject_reposicion"
  | .withdraw => "withdraw" | .issueIce => "issue_ice"
  | .requireSectoralPermit => "require_sectoral_permit"
  | .issueRequiredPermit => "issue_required_permit"
  | .permitDeemedGranted => "permit_deemed_granted"
  | .proceedWithoutPronouncement => "proceed_without_pronouncement"
  | .qualifyFavourably => "qualify_favourably"
  | .qualifyWithConditions => "qualify_with_conditions"
  | .qualifyUnfavourably => "qualify_unfavourably"
  | .denounceDelay => "denounce_delay"
  | .certifyDeemedApproval => "certify_deemed_approval"
  | .grantPasEnvironmental => "grant_pas_environmental"
  | .grantPasMixed => "grant_pas_mixed"
  | .denyRelatedPermits => "deny_related_permits"
  | .fileReclamacion => "file_reclamacion"
  | .becomesFirm => "becomes_firm"
  | .rejectReclamacion => "reject_reclamacion"
  | .upholdReclamacionModifying => "uphold_reclamacion_modifying"
  | .upholdReclamacionReversing => "uphold_reclamacion_reversing"
  | .deemedRejection => "deemed_rejection"
  | .sueInTribunal => "sue_in_tribunal"
  | .tribunalConfirms => "tribunal_confirms"
  | .tribunalAnnuls => "tribunal_annuls"
  | .grantInjunction => "grant_injunction"
  | .appealInterlocutory => "appeal_interlocutory"
  | .fileCasacion => "file_casacion"
  | .supremeCourtRejectsCasacion => "supreme_court_rejects_casacion"
  | .supremeCourtUpholdsCasacion => "supreme_court_upholds_casacion"
  | .fileAnew => "file_anew"
  | .courtOfAppealsRules => "court_of_appeals_rules"
  | .reopenAfterAnnulment => "reopen_after_annulment"
  | .reportExecutionStart => "report_execution_start"
  | .requireLapseDeclaration => "require_lapse_declaration"
  | .declareLapse => "declare_lapse"
  | .requestRevision => "request_revision"
  | .decideRevision => "decide_revision"
  | .inspect => "inspect"
  | .orderProvisionalSuspension => "order_provisional_suspension"
  | .liftProvisionalSuspension => "lift_provisional_suspension"
  | .formulateCharges => "formulate_charges"
  | .fileComplianceProgramme => "file_compliance_programme"
  | .approveComplianceProgramme => "approve_compliance_programme"
  | .rejectComplianceProgramme => "reject_compliance_programme"
  | .declareProgrammeMet => "declare_programme_met"
  | .declareProgrammeBreached => "declare_programme_breached"
  | .imposeWarningOrFine => "impose_warning_or_fine"
  | .orderClosure => "order_closure"
  | .revokeRca => "revoke_rca"
  | .consultaApproves => "consulta_approves"
  | .consultaRejects => "consulta_rejects"
  | .claimAgainstSma => "claim_against_sma"
  | .payFineWithDiscount => "pay_fine_with_discount"
  | .tribunalUpholdsSanction => "tribunal_upholds_sanction"
  | .tribunalAnnulsSanction => "tribunal_annuls_sanction"

/-- A dead end: no event moves the case on. -/
def State.terminal : State → Bool
  | .inadmissible | .returned | .withdrawn | .rcaLapsed | .rcaRevoked => true
  | _ => false

/-- The phase a state belongs to (process-map.md); a boundary state belongs to the next one. -/
def State.phase : State → Nat
  | .idea | .pertinenciaRequested | .notRequired | .outsideSeia | .toBeFiled => 0
  | .filed | .inadmissible => 1
  | .iceIssued | .awaitingPermit | .delayDenounced | .rcaFavourable | .rcaUnfavourable => 3
  | .rcaFirmFavourable | .deemedApproved
  | .executing | .lapseVerified | .rcaLapsed | .revisionUnderway | .provisionallySuspended | .sanctionProcedure | .programmeFiled
  | .programmeRunning | .sanctionImposed | .sanctionChallenged | .closureInConsulta | .revocationInConsulta | .rcaRevoked => 5
  | .admitted | .awaitingAdenda | .adendaReview | .newParticipationRound
  | .earlyTerminated | .reposicionPending | .returned | .withdrawn => 2
  | .reclamacionOnFavourable | .reclamacionOnUnfavourable | .decidedOnFavourable
  | .decidedOnUnfavourable | .reversedToFavourable | .reversedToUnfavourable
  | .tribunalOnFavourable | .tribunalOnUnfavourable | .sentencedOnFavourable
  | .sentencedOnUnfavourable | .annulledOnFavourable | .annulledOnUnfavourable
  | .cassationOnFavourable | .cassationOnUnfavourable | .cassationOnAnnulmentFavourable
  | .cassationOnAnnulmentUnfavourable | .rcaFirmUnfavourable => 4

/-- The legal clock is stopped: while the Adenda is awaited (Ley arts. 15, 18) and during a new
PAC or PCPI round after a substantive Adenda (RSEIA arts. 92, 96). -/
def State.clockStopped : State → Bool
  | .awaitingAdenda | .newParticipationRound => true
  | _ => false

theorem Actor.all_complete (a : Actor) : a ∈ Actor.all := by cases a <;> decide
theorem State.all_complete (s : State) : s ∈ State.all := by cases s <;> decide
theorem Event.all_complete (e : Event) : e ∈ Event.all := by cases e <;> decide

end Seia
