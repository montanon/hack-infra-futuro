---------------------------- MODULE SeiaProcedure ----------------------------
(***************************************************************************)
(* The SEIA's parallel protocol for one case (ADR-0018, HIF-19).           *)
(*                                                                         *)
(* The Lean kernel (formal/lean/Seia/*.lean, generated into               *)
(* seia_fsm_gen.py) proves single steps. This model checks the             *)
(* interleavings around them: two agencies reporting, PAC and PCPI running *)
(* in parallel with the evaluation, the Adenda stopping the clock while    *)
(* reports are pending, and overlapping appeals and court proceedings.     *)
(* Its level is .agents/skills/corpus/seia/process-map.md (phases 1-4);    *)
(* every legal fact below cites the article that file gives for it.        *)
(*                                                                         *)
(* Names. `st` holds the kernel's State.py names and `last` the            *)
(* Event.py / Actor.py names of the step just taken, so a TLC trace        *)
(* (tlc -simulate) can be replayed against the generated Python (HIF-21).  *)
(* Steps with last.kernel = FALSE are spec-level: the kernel has no event  *)
(* for them, and a replay must skip them (or the kernel must gain them):   *)
(*   - report_deadline_lapses: an agency's report deadline (RSEIA arts.    *)
(*     35, 47: E 30 / D 15 días) passes with no report. In the kernel it   *)
(*     is a fact the clock (HIF-18) knows, not an event.                   *)
(*   - deem_report: the DEEMED-REPORT RULE. The SEA considers only agency  *)
(*     pronouncements delivered on time (Ley 19.300 art. 81 a, Ley 21.850  *)
(*     art. 11 N° 9), so a report past its deadline is settled as "no     *)
(*     pronouncement" and the evaluation goes on. KERNEL GAP: the kernel   *)
(*     has no such event, agency_report is a self-loop, and issue_ice      *)
(*     guards only `participation_closed`, so the kernel itself does not   *)
(*     block the planted bug below.                                        *)
(*   - the reset of the reports when the Adenda is filed (agencies report  *)
(*     on the Adenda, RSEIA arts. 40, 52; procedure.md), the reports and   *)
(*     participation guards on issue_icsara, the reports guard on          *)
(*     issue_ice and adenda_lapsed, and the Tribunal waiting for a pending *)
(*     interlocutory appeal: orderings the kernel does not encode. All are *)
(*     inferred. The corpus gives the on-time rule (art. 81 a) but no      *)
(*     deeming act and no rule that the ICE waits for the reports; that    *)
(*     wait is this spec's reading of art. 81 a (the HIF-19 design).       *)
(*                                                                         *)
(* Replay notes (HIF-21). Traces start in `filed` (last.event = file_dia / *)
(* file_eia); the kernel reaches it from to_be_filed, so start the replay  *)
(* there. request_pac folds in the SEA's order: the kernel passes          *)
(* pac_due as a fact. Kernel steps not modelled: request_urgency,          *)
(* declare_special_regime, publish_*, notify_sma_of_pas,                   *)
(* hold_indigenous_meetings, terminate_early and reposición,               *)
(* qualify_with_conditions (same target as qualify_favourably), the PAS    *)
(* events, file_anew and phase 5. The spec allows one injunction per case; *)
(* the kernel allows more.                                                 *)
(*                                                                         *)
(* Abstractions. One case (cases are independent). Two agencies; PAC and   *)
(* PCPI as optional flags; one ICSARA/Adenda round and at most one new     *)
(* participation round; two challengers (titular, citizen); at most        *)
(* MaxRemands annulments or upheld casaciones. Day counts are not          *)
(* modelled: a period that lapses is a step the clock may take. Not        *)
(* modelled: early termination, urgency, the special regime, publicity,    *)
(* the PAS, and phase 5. rca_firm_* and deemed_approved end this model;    *)
(* in the kernel phase 5 goes on from them.                                *)
(*                                                                         *)
(* DeemedReportRule = TRUE : the ICE waits until each report is in or      *)
(*                           deemed (the design).                          *)
(* DeemedReportRule = FALSE: the ICE may be issued while a report is       *)
(*                           pending past its deadline (the planted bug).  *)
(***************************************************************************)
EXTENDS Naturals, Sequences

CONSTANTS Agencies,         \* the OAECA asked to report (Ley 19.300 arts. 8, 9 ter)
          MaxRemands,       \* bound on annulments and upheld casaciones (keeps the model finite)
          DeemedReportRule  \* TRUE: the design; FALSE: the planted bug

VARIABLES st,          \* the kernel state (State.py)
          clock,       \* the evaluation clock: "off", "running", "stopped"
          reports,     \* each agency's report: "pending", "overdue", "reported", "deemed"
          pac,         \* PAC: "na" (not due), "due", "open", "closed"
          pcpi,        \* PCPI: same values
          isEia,       \* EIA (TRUE) or DIA (FALSE), fixed at filing
          ice,         \* history: an ICE was issued
          adendaUsed,  \* the one ICSARA/Adenda round was used
          newRoundUsed,\* the one new participation round was used
          permitAsked, \* the qualification was blocked once for a sectoral permit
          claimed,     \* who filed a reclamación (standing before the Tribunal)
          injunction,  \* the Tribunal granted its injunction
          interloc,    \* appeal of an interlocutory ruling: "none", "pending", "ruled"
          remands,     \* annulments and upheld casaciones so far
          rcas,        \* RCAs issued by a qualification vote
          finals,      \* final outcomes: an RCA became firm, or a deemed approval
          last         \* the step just taken: [event, actor, kernel]

vars == <<st, clock, reports, pac, pcpi, isEia, ice, adendaUsed, newRoundUsed, permitAsked,
          claimed, injunction, interloc, remands, rcas, finals, last>>

Parties == {"titular", "citizen"}   \* who may challenge (Ley 19.300 art. 20; Ley 19.880 art. 21)
Dirs == {"favourable", "unfavourable"}
Other(d) == IF d = "favourable" THEN "unfavourable" ELSE "favourable"
Track(prefix) == {prefix \o d : d \in Dirs}

Evaluating == {"admitted", "awaiting_adenda", "adenda_review", "new_participation_round"}
\* Kernel State.clockStopped: the Adenda and a new PAC/PCPI round (Ley arts. 15, 18; RSEIA arts. 92, 96).
ClockStoppedStates == {"awaiting_adenda", "new_participation_round"}
\* Kernel: agency_report is allowed only here (Ley arts. 8, 9 ter; RSEIA art. 107).
ReportStates == {"admitted", "adenda_review"}
Qualifying == {"ice_issued", "delay_denounced"}
AppealStates == UNION {Track(p) : p \in {"rca_", "reclamacion_on_", "decided_on_", "reversed_to_",
                                        "tribunal_on_", "sentenced_on_", "annulled_on_",
                                        "cassation_on_", "cassation_on_annulment_"}}
FirmStates == Track("rca_firm_")
Terminal == {"inadmissible", "withdrawn", "deemed_approved"} \cup FirmStates
States == {"filed"} \cup Evaluating \cup {"ice_issued", "awaiting_permit", "delay_denounced"}
          \cup AppealStates \cup Terminal

\* The appeal body: Director Ejecutivo (DIA) or Comité de Ministros (EIA), Ley 19.300 art. 20.
AppealBody == IF isEia THEN "ministers" ELSE "sea"

\* Kernel guard participation_closed: no PAC or PCPI due or open.
ParticipationClosed == pac \notin {"due", "open"} /\ pcpi \notin {"due", "open"}

\* A report counts as settled for the ICE. With the rule, only if it came in or was deemed
\* (Ley 19.300 art. 81 a). The bug also accepts one that is merely past its deadline.
Settled(a) == IF DeemedReportRule THEN reports[a] \in {"reported", "deemed"}
                                  ELSE reports[a] # "pending"
ReportsSettled == \A a \in Agencies : Settled(a)

Step(e, a) == last' = [event |-> e, actor |-> a, kernel |-> TRUE]
SpecStep(e, a) == last' = [event |-> e, actor |-> a, kernel |-> FALSE]

TypeOK ==
    /\ st \in States
    /\ clock \in {"off", "running", "stopped"}
    /\ reports \in [Agencies -> {"pending", "overdue", "reported", "deemed"}]
    /\ pac \in {"na", "due", "open", "closed"}
    /\ pcpi \in {"na", "due", "open", "closed"}
    /\ isEia \in BOOLEAN
    /\ ice \in BOOLEAN
    /\ adendaUsed \in BOOLEAN /\ newRoundUsed \in BOOLEAN /\ permitAsked \in BOOLEAN
    /\ claimed \in [Parties -> BOOLEAN]
    /\ injunction \in BOOLEAN
    /\ interloc \in {"none", "pending", "ruled"}
    /\ remands \in 0..MaxRemands
    /\ rcas \in Nat /\ finals \in Nat
    /\ last \in [event : STRING, actor : STRING, kernel : BOOLEAN]

\* A filed DIA or EIA (file_dia / file_eia). PAC: EIA always; DIA only once requested and
\* ordered (request_pac below; Ley 19.300 arts. 29, 30 bis). PCPI: EIA directly affecting
\* indigenous groups (RSEIA art. 85).
Init ==
    /\ st = "filed"
    /\ clock = "off"
    /\ reports = [a \in Agencies |-> "pending"]
    /\ isEia \in BOOLEAN
    /\ pac = IF isEia THEN "due" ELSE "na"
    /\ pcpi \in IF isEia THEN {"na", "due"} ELSE {"na"}
    /\ ice = FALSE
    /\ adendaUsed = FALSE /\ newRoundUsed = FALSE /\ permitAsked = FALSE
    /\ claimed = [p \in Parties |-> FALSE]
    /\ injunction = FALSE
    /\ interloc = "none"
    /\ remands = 0 /\ rcas = 0 /\ finals = 0
    /\ last = [event |-> IF isEia THEN "file_eia" ELSE "file_dia", actor |-> "titular", kernel |-> TRUE]

-----------------------------------------------------------------------------
\* Phase 1 · admission (RSEIA art. 31). The evaluation clock starts.

Admit ==
    /\ st = "filed"
    /\ st' = "admitted" /\ clock' = "running"
    /\ Step("admit", "sea")
    /\ UNCHANGED <<reports, pac, pcpi, isEia, ice, adendaUsed, newRoundUsed, permitAsked,
                   claimed, injunction, interloc, remands, rcas, finals>>

DeclareInadmissible ==
    /\ st = "filed"
    /\ st' = "inadmissible"
    /\ Step("declare_inadmissible", "sea")
    /\ UNCHANGED <<clock, reports, pac, pcpi, isEia, ice, adendaUsed, newRoundUsed, permitAsked,
                   claimed, injunction, interloc, remands, rcas, finals>>

-----------------------------------------------------------------------------
\* Phase 2 · evaluation. Agencies, PAC and PCPI run in parallel (process-map.md, phases 1-2).

\* An agency reports (Ley 19.300 arts. 8, 9 ter; RSEIA arts. 35, 47).
AgencyReport(a) ==
    /\ st \in ReportStates
    /\ reports[a] = "pending"
    /\ reports' = [reports EXCEPT ![a] = "reported"]
    /\ Step("agency_report", "oaeca")
    /\ UNCHANGED <<st, clock, pac, pcpi, isEia, ice, adendaUsed, newRoundUsed, permitAsked,
                   claimed, injunction, interloc, remands, rcas, finals>>

\* Spec-level. The report deadline (E 30 / D 15 días, RSEIA arts. 35, 47) passes. It counts
\* only while the clock runs: the clock does not stop for agency reports, only for the Adenda
\* and new rounds (process-map.md, "Traps first"; RSEIA arts. 92, 96).
ReportDeadlineLapses(a) ==
    /\ st \in ReportStates
    /\ clock = "running"
    /\ reports[a] = "pending"
    /\ reports' = [reports EXCEPT ![a] = "overdue"]
    /\ SpecStep("report_deadline_lapses", "clock")
    /\ UNCHANGED <<st, clock, pac, pcpi, isEia, ice, adendaUsed, newRoundUsed, permitAsked,
                   claimed, injunction, interloc, remands, rcas, finals>>

\* Spec-level, the deemed-report rule: the SEA considers only pronouncements delivered on time
\* (Ley 19.300 art. 81 a), so an overdue report is settled as "none" and the evaluation goes on.
DeemReport(a) ==
    /\ DeemedReportRule
    /\ st \in ReportStates
    /\ reports[a] = "overdue"
    /\ reports' = [reports EXCEPT ![a] = "deemed"]
    /\ SpecStep("deem_report", "sea")
    /\ UNCHANGED <<st, clock, pac, pcpi, isEia, ice, adendaUsed, newRoundUsed, permitAsked,
                   claimed, injunction, interloc, remands, rcas, finals>>

\* PAC (Ley 19.300 arts. 29, 30 bis; RSEIA arts. 90, 94) and PCPI (RSEIA art. 85) open on the
\* admitted case and close at any point of the evaluation.
\* DIA: >= 2 organisations or >= 10 affected persons request PAC and the SEA orders it
\* (Ley 19.300 art. 30 bis; RSEIA art. 94). The order is folded into this step.
RequestPac ==
    /\ st = "admitted" /\ ~isEia /\ pac = "na"
    /\ pac' = "due"
    /\ Step("request_pac", "citizen")
    /\ UNCHANGED <<st, clock, reports, pcpi, isEia, ice, adendaUsed, newRoundUsed, permitAsked,
                   claimed, injunction, interloc, remands, rcas, finals>>

OpenPac ==
    /\ st = "admitted" /\ pac = "due"
    /\ pac' = "open"
    /\ Step("open_pac", "sea")
    /\ UNCHANGED <<st, clock, reports, pcpi, isEia, ice, adendaUsed, newRoundUsed, permitAsked,
                   claimed, injunction, interloc, remands, rcas, finals>>

ClosePac ==
    /\ st \in Evaluating /\ pac = "open"
    /\ pac' = "closed"
    /\ Step("close_pac", "sea")
    /\ UNCHANGED <<st, clock, reports, pcpi, isEia, ice, adendaUsed, newRoundUsed, permitAsked,
                   claimed, injunction, interloc, remands, rcas, finals>>

OpenPcpi ==
    /\ st = "admitted" /\ pcpi = "due"
    /\ pcpi' = "open"
    /\ Step("open_pcpi", "sea")
    /\ UNCHANGED <<st, clock, reports, pac, isEia, ice, adendaUsed, newRoundUsed, permitAsked,
                   claimed, injunction, interloc, remands, rcas, finals>>

ClosePcpi ==
    /\ st \in Evaluating /\ pcpi = "open"
    /\ pcpi' = "closed"
    /\ Step("close_pcpi", "sea")
    /\ UNCHANGED <<st, clock, reports, pac, isEia, ice, adendaUsed, newRoundUsed, permitAsked,
                   claimed, injunction, interloc, remands, rcas, finals>>

\* ICSARA: the clock stops while the Adenda is awaited (RSEIA arts. 38, 50). One round only.
\* Spec-level guards: the ICSARA follows the agencies' reports (process-map.md: reports, then
\* ICSARA) and participation has opened (it runs from admission, Ley arts. 28-30 bis).
IssueIcsara ==
    /\ st = "admitted" /\ ~adendaUsed
    /\ ReportsSettled
    /\ pac # "due" /\ pcpi # "due"
    /\ st' = "awaiting_adenda" /\ clock' = "stopped" /\ adendaUsed' = TRUE
    /\ Step("issue_icsara", "sea")
    /\ UNCHANGED <<reports, pac, pcpi, isEia, ice, newRoundUsed, permitAsked,
                   claimed, injunction, interloc, remands, rcas, finals>>

\* The Adenda restarts the clock; the agencies report on it (RSEIA arts. 38, 40, 50, 52).
FileAdenda ==
    /\ st = "awaiting_adenda"
    /\ st' = "adenda_review" /\ clock' = "running"
    /\ reports' = [a \in Agencies |-> "pending"]
    /\ Step("file_adenda", "titular")
    /\ UNCHANGED <<pac, pcpi, isEia, ice, adendaUsed, newRoundUsed, permitAsked,
                   claimed, injunction, interloc, remands, rcas, finals>>

\* No Adenda in time: the ICE is drafted (RSEIA arts. 37, 41, 43, 53-55).
AdendaLapsed ==
    /\ st = "awaiting_adenda"
    /\ ParticipationClosed /\ ReportsSettled
    /\ st' = "ice_issued" /\ clock' = "running" /\ ice' = TRUE
    /\ Step("adenda_lapsed", "sea")
    /\ UNCHANGED <<reports, pac, pcpi, isEia, adendaUsed, newRoundUsed, permitAsked,
                   claimed, injunction, interloc, remands, rcas, finals>>

\* A substantive Adenda reopens participation with the clock stopped: EIA PAC and PCPI, DIA PAC
\* only if it had PAC (Ley arts. 29, 30 bis; RSEIA arts. 92, 96).
OpenNewParticipationRound ==
    /\ st = "adenda_review" /\ ~newRoundUsed
    /\ isEia \/ pac # "na"
    /\ st' = "new_participation_round" /\ clock' = "stopped" /\ newRoundUsed' = TRUE
    /\ pac' = IF pac = "na" THEN "na" ELSE "open"
    /\ pcpi' = IF pcpi = "na" THEN "na" ELSE "open"
    /\ Step("open_new_participation_round", "sea")
    /\ UNCHANGED <<reports, isEia, ice, adendaUsed, permitAsked,
                   claimed, injunction, interloc, remands, rcas, finals>>

CloseNewParticipationRound ==
    /\ st = "new_participation_round"
    /\ st' = "adenda_review" /\ clock' = "running"
    /\ Step("close_new_participation_round", "sea")
    /\ UNCHANGED <<reports, pac, pcpi, isEia, ice, adendaUsed, newRoundUsed, permitAsked,
                   claimed, injunction, interloc, remands, rcas, finals>>

\* The ICE (RSEIA arts. 44, 56): participation closed. Spec-level guard (inferred, the spec's
\* reading of Ley 19.300 art. 81 a): with the rule, every report came in or was deemed.
IssueIce ==
    /\ st \in {"admitted", "adenda_review"}
    /\ ParticipationClosed /\ ReportsSettled
    /\ st' = "ice_issued" /\ ice' = TRUE
    /\ Step("issue_ice", "sea")
    /\ UNCHANGED <<clock, reports, pac, pcpi, isEia, adendaUsed, newRoundUsed, permitAsked,
                   claimed, injunction, interloc, remands, rcas, finals>>

\* The proponent may withdraw at any time before the RCA (Ley 19.880 art. 42). A free choice:
\* it gets no fairness, so it cannot rescue a case that would otherwise be stuck.
Withdraw ==
    /\ st \in {"filed"} \cup Evaluating \cup {"ice_issued", "awaiting_permit", "delay_denounced"}
    /\ st' = "withdrawn" /\ clock' = "off"
    /\ Step("withdraw", "titular")
    /\ UNCHANGED <<reports, pac, pcpi, isEia, ice, adendaUsed, newRoundUsed, permitAsked,
                   claimed, injunction, interloc, remands, rcas, finals>>

-----------------------------------------------------------------------------
\* Phase 3 · qualification, on the ICE only (Ley 19.300 art. 9 bis; RSEIA art. 59).

Qualify(e, d) ==
    /\ st \in Qualifying
    /\ st' = "rca_" \o d /\ clock' = "off" /\ rcas' = rcas + 1
    /\ Step(e, "sea")
    /\ UNCHANGED <<reports, pac, pcpi, isEia, ice, adendaUsed, newRoundUsed, permitAsked,
                   claimed, injunction, interloc, remands, finals>>

\* The vote is blocked by a missing sectoral permit: issued, or deemed granted after E 15 /
\* D 10 días (Ley 19.300 arts. 15, 18; RSEIA arts. 46, 58).
RequireSectoralPermit ==
    /\ st = "ice_issued" /\ ~permitAsked
    /\ st' = "awaiting_permit" /\ permitAsked' = TRUE
    /\ Step("require_sectoral_permit", "sea")
    /\ UNCHANGED <<clock, reports, pac, pcpi, isEia, ice, adendaUsed, newRoundUsed,
                   claimed, injunction, interloc, remands, rcas, finals>>

PermitArrives(e, a) ==
    /\ st = "awaiting_permit"
    /\ st' = "ice_issued"
    /\ Step(e, a)
    /\ UNCHANGED <<clock, reports, pac, pcpi, isEia, ice, adendaUsed, newRoundUsed, permitAsked,
                   claimed, injunction, interloc, remands, rcas, finals>>

\* Positive silence: the proponent denounces the delay; with no decision within 5 días the
\* SEA certifies the deemed approval (Ley 19.880 art. 64; Ley 19.300 art. 19 bis; RSEIA art. 66).
DenounceDelay ==
    /\ st = "ice_issued"
    /\ st' = "delay_denounced"
    /\ Step("denounce_delay", "titular")
    /\ UNCHANGED <<clock, reports, pac, pcpi, isEia, ice, adendaUsed, newRoundUsed, permitAsked,
                   claimed, injunction, interloc, remands, rcas, finals>>

CertifyDeemedApproval ==
    /\ st = "delay_denounced"
    /\ st' = "deemed_approved" /\ clock' = "off" /\ finals' = finals + 1
    /\ Step("certify_deemed_approval", "sea")
    /\ UNCHANGED <<reports, pac, pcpi, isEia, ice, adendaUsed, newRoundUsed, permitAsked,
                   claimed, injunction, interloc, remands, rcas>>

-----------------------------------------------------------------------------
\* Phase 4 · appeals and courts (Ley 19.300 art. 20 as replaced by Ley 21.850; Ley 20.600).
\* The RCA takes effect when notified and appeals do not hold it back (Ley 19.880 arts. 51, 57),
\* so each state carries the direction d of the RCA under review.

Unchanged4 == UNCHANGED <<clock, reports, pac, pcpi, isEia, ice, adendaUsed, newRoundUsed,
                          permitAsked, rcas>>

\* Reclamación within 30 días by the titular or an interested party; all reclamaciones are
\* decided in one act, so a second one joins the pending one (art. 20, 20 d).
FileReclamacion(p) ==
    \E d \in Dirs :
        /\ st \in {"rca_" \o d, "reclamacion_on_" \o d}
        /\ ~claimed[p]
        /\ st' = "reclamacion_on_" \o d
        /\ claimed' = [claimed EXCEPT ![p] = TRUE]
        /\ Step("file_reclamacion", p)
        /\ Unchanged4 /\ UNCHANGED <<injunction, interloc, remands, finals>>

\* No reclamación, no suit, no casación in time: the RCA is firm (arts. 20, 20 e, 25;
\* Ley 20.600 art. 26, inferred for the sentence).
BecomesFirm ==
    \E d \in Dirs :
        /\ st \in {"rca_" \o d, "decided_on_" \o d, "reversed_to_" \o d, "sentenced_on_" \o d}
        /\ st' = "rca_firm_" \o d /\ finals' = finals + 1
        /\ Step("becomes_firm", "clock")
        /\ Unchanged4 /\ UNCHANGED <<claimed, injunction, interloc, remands>>

\* The appeal body rejects, or upholds modifying the RCA (art. 20).
Decide(e) ==
    \E d \in Dirs :
        /\ st = "reclamacion_on_" \o d
        /\ st' = "decided_on_" \o d
        /\ Step(e, AppealBody)
        /\ Unchanged4 /\ UNCHANGED <<claimed, injunction, interloc, remands, finals>>

\* Upheld reversing: effective only after the court deadline (art. 20 e).
UpholdReversing ==
    \E d \in Dirs :
        /\ st = "reclamacion_on_" \o d
        /\ st' = "reversed_to_" \o Other(d)
        /\ Step("uphold_reclamacion_reversing", AppealBody)
        /\ Unchanged4 /\ UNCHANGED <<claimed, injunction, interloc, remands, finals>>

\* No decision in D 30 / E 60 días: deemed rejected by certificate (art. 20 g).
DeemedRejection ==
    \E d \in Dirs :
        /\ st = "reclamacion_on_" \o d
        /\ st' = "decided_on_" \o d
        /\ Step("deemed_rejection", "clock")
        /\ Unchanged4 /\ UNCHANGED <<claimed, injunction, interloc, remands, finals>>

\* Tribunal Ambiental within 20 días, only those who filed the reclamación (art. 20 e;
\* Ley 20.600 arts. 17 N° 5, 18 N° 5).
SueInTribunal(p) ==
    \E d \in Dirs :
        /\ st \in {"decided_on_" \o d, "reversed_to_" \o d}
        /\ claimed[p]
        /\ st' = "tribunal_on_" \o d
        /\ Step("sue_in_tribunal", p)
        /\ Unchanged4 /\ UNCHANGED <<claimed, injunction, interloc, remands, finals>>

\* Running beside the Tribunal's case: an injunction (Ley 20.600 art. 24; 6 months at most,
\* so once here) and an appeal of an interlocutory ruling to the Corte de Apelaciones in 10 días
\* (Ley 20.600 art. 26). The case stays before the Tribunal.
GrantInjunction ==
    \E d \in Dirs :
        /\ st = "tribunal_on_" \o d /\ ~injunction
        /\ injunction' = TRUE
        /\ Step("grant_injunction", "court")
        /\ Unchanged4 /\ UNCHANGED <<st, claimed, interloc, remands, finals>>

AppealInterlocutory(p) ==
    \E d \in Dirs :
        /\ st = "tribunal_on_" \o d /\ claimed[p] /\ interloc = "none"
        /\ interloc' = "pending"
        /\ Step("appeal_interlocutory", p)
        /\ Unchanged4 /\ UNCHANGED <<st, claimed, injunction, remands, finals>>

CourtOfAppealsRules ==
    \E d \in Dirs :
        /\ st = "tribunal_on_" \o d /\ interloc = "pending"
        /\ interloc' = "ruled"
        /\ Step("court_of_appeals_rules", "court")
        /\ Unchanged4 /\ UNCHANGED <<st, claimed, injunction, remands, finals>>

\* The sentence (Ley 20.600 arts. 17 N° 5, 30). Spec-level guard (inferred): it waits for a
\* pending interlocutory appeal, since the kernel fires court_of_appeals_rules only before it.
TribunalConfirms ==
    \E d \in Dirs :
        /\ st = "tribunal_on_" \o d /\ interloc # "pending"
        /\ st' = "sentenced_on_" \o d
        /\ Step("tribunal_confirms", "court")
        /\ Unchanged4 /\ UNCHANGED <<claimed, injunction, interloc, remands, finals>>

TribunalAnnuls ==
    \E d \in Dirs :
        /\ st = "tribunal_on_" \o d /\ interloc # "pending" /\ remands < MaxRemands
        /\ st' = "annulled_on_" \o d /\ remands' = remands + 1
        /\ Step("tribunal_annuls", "court")
        /\ Unchanged4 /\ UNCHANGED <<claimed, injunction, interloc, finals>>

\* Casación to the Corte Suprema against the sentencia definitiva (Ley 20.600 art. 26).
FileCasacion(p) ==
    \E d \in Dirs :
        \/ /\ st = "sentenced_on_" \o d
           /\ st' = "cassation_on_" \o d
           /\ Step("file_casacion", p)
           /\ Unchanged4 /\ UNCHANGED <<claimed, injunction, interloc, remands, finals>>
        \/ /\ st = "annulled_on_" \o d
           /\ st' = "cassation_on_annulment_" \o d
           /\ Step("file_casacion", p)
           /\ Unchanged4 /\ UNCHANGED <<claimed, injunction, interloc, remands, finals>>

\* The corpus does not give what follows each outcome (kernel rows marked inferred).
SupremeCourtRejectsCasacion ==
    \E d \in Dirs :
        \/ /\ st = "cassation_on_" \o d
           /\ st' = "rca_firm_" \o d /\ finals' = finals + 1
           /\ Step("supreme_court_rejects_casacion", "court")
           /\ Unchanged4 /\ UNCHANGED <<claimed, injunction, interloc, remands>>
        \/ /\ st = "cassation_on_annulment_" \o d
           /\ st' = "reclamacion_on_" \o d
           /\ Step("supreme_court_rejects_casacion", "court")
           /\ Unchanged4 /\ UNCHANGED <<claimed, injunction, interloc, remands, finals>>

SupremeCourtUpholdsCasacion ==
    \E d \in Dirs :
        /\ st \in {"cassation_on_" \o d, "cassation_on_annulment_" \o d}
        /\ remands < MaxRemands
        /\ st' = "tribunal_on_" \o d /\ remands' = remands + 1
        /\ Step("supreme_court_upholds_casacion", "court")
        /\ Unchanged4 /\ UNCHANGED <<claimed, injunction, interloc, finals>>

\* After an annulment the reclamación is decided again (Ley 20.600 arts. 17 N° 5, 30; inferred).
ReopenAfterAnnulment ==
    \E d \in Dirs :
        /\ st = "annulled_on_" \o d
        /\ st' = "reclamacion_on_" \o d
        /\ Step("reopen_after_annulment", "sea")
        /\ Unchanged4 /\ UNCHANGED <<claimed, injunction, interloc, remands, finals>>

-----------------------------------------------------------------------------

\* Every step some actor or the clock is bound to take eventually.
Progress ==
    \/ Admit \/ DeclareInadmissible
    \/ \E a \in Agencies : AgencyReport(a) \/ ReportDeadlineLapses(a) \/ DeemReport(a)
    \/ RequestPac \/ OpenPac \/ ClosePac \/ OpenPcpi \/ ClosePcpi
    \/ IssueIcsara \/ FileAdenda \/ AdendaLapsed
    \/ OpenNewParticipationRound \/ CloseNewParticipationRound \/ IssueIce
    \/ Qualify("qualify_favourably", "favourable") \/ Qualify("qualify_unfavourably", "unfavourable")
    \/ RequireSectoralPermit
    \/ PermitArrives("issue_required_permit", "oaeca") \/ PermitArrives("permit_deemed_granted", "clock")
    \/ DenounceDelay \/ CertifyDeemedApproval
    \/ \E p \in Parties : FileReclamacion(p) \/ SueInTribunal(p) \/ AppealInterlocutory(p) \/ FileCasacion(p)
    \/ BecomesFirm \/ Decide("reject_reclamacion") \/ Decide("uphold_reclamacion_modifying")
    \/ UpholdReversing \/ DeemedRejection
    \/ GrantInjunction \/ CourtOfAppealsRules \/ TribunalConfirms \/ TribunalAnnuls
    \/ SupremeCourtRejectsCasacion \/ SupremeCourtUpholdsCasacion \/ ReopenAfterAnnulment

\* The case has ended (in this model's scope): the system rests.
Done == st \in Terminal /\ UNCHANGED vars

Next == Progress \/ Withdraw \/ Done

Spec == Init /\ [][Next]_vars /\ WF_vars(Progress)

-----------------------------------------------------------------------------
\* Safety.

\* No RCA, and no deemed approval, without an ICE (Ley 19.300 art. 9 bis).
NoRcaWithoutIce == (st \in AppealStates \cup FirmStates \cup {"deemed_approved"} \/ rcas > 0) => ice

\* The clock is never running during an Adenda or a new participation round (kernel
\* State.clockStopped; Ley arts. 15, 18; RSEIA arts. 92, 96). The clock is set in the same
\* steps as the state, so this guards edits to those steps.
ClockStoppedDuringAdenda == st \in ClockStoppedStates => clock = "stopped"

\* At most one RCA from the vote, and at most one final outcome, per case. In this model it
\* holds by construction (qualifying states are never re-entered, finals lead to terminal
\* states): it guards edits to the model, such as a re-qualification after a remand.
AtMostOneFinalRca == rcas <= 1 /\ finals <= 1

\* The ICE rests only on reports that came in or were deemed (Ley 19.300 art. 81 a).
\* The planted bug breaks this one.
IceOnlyOnSettledReports == ice => \A a \in Agencies : reports[a] \in {"reported", "deemed"}

\* Liveness: under fairness, every case reaches a terminal state.
EveryCaseEnds == <>(st \in Terminal)
=============================================================================
