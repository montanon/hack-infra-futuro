# End-to-end process map (one diagram, every branch)
- Sources: Ley 19.300 via https://www.leychile.cl/Consulta/obtxml?opt=7&idNorma=30667 (BCN version 2026-10-17, in force 2026-11-01; arts. 8-9 ter, 15, 15 bis, 18 bis, 19 bis, 20, 24, 24 bis, 25 ter, 25 quinquies, 25 septies, 29, 30 bis, 88), Ley 21.850 (Diario Oficial 2026-10-17) arts. 11, 14, noveno and décimo tercero transitorios, Ley 20.417 art. 2 (LOSMA) arts. 3, 36-38, 42, 56 (consolidated 2023-09-06), DS 40/2012 via https://www.leychile.cl/Consulta/obtxml?opt=7&idNorma=1053563 (version 2026-01-21; arts. 18, 19, 23, 27, 67, 79, 81, 92, 96, 107, 108), Ley 21.770 art. 4, Ley 20.600 arts. 17, 18, 24, 26, 30, 47 (BCN version 2026-10-17), Ley 19.880 arts. 25, 42, 51, 53, 57, 64, RSEIA arts. 32, 36-37, 41, 43, 46, 48, 53-55, 58, 66, 73-74, 77-78, LOSMA arts. 3, 37 bis, 39, 55, 57, 62, SEA diagrams at https://www.sea.gob.cl/evaluacion-de-impacto-ambiental/cual-es-el-proceso-de-evaluacion-de-impacto-ambiental; law texts as in force on 2026-12-05; audited claim by claim by an independent review on 2026-12-05
- Last verified: 2026-12-05
- Confidence: official

The whole life of a project in the SEIA, from "do I have to enter?" to the SMA's last sanction.
SEA publishes only the pieces (instrument choice, DIA flow, EIA flow: `entry.md`,
`procedure.md`); this file joins them and adds what SEA's diagrams leave out: early
termination, PAC and PCPI in parallel, the art. 25 septies special regime, appeals, courts,
and life after the RCA. Who each actor is: `actors.md`.

## Traps first

- **Ley 21.850 was published 2026-10-17 but its SEIA changes are in force from 2026-11-01**
  (noveno transitorio: first day of the following month). Between those dates the old art. 20
  applied. Ley 21.850 has **no transitional rule** for reclamaciones, evaluations or court cases
  already pending on 2026-11-01 (all 24 transitorios read); how they are treated is for a lawyer.
- **Days**: every deadline in Ley 19.300 is in días hábiles (Ley art. 88), including the 20
  días to go to court (art. 20 e), and so is every deadline in the RSEIA (RSEIA art. 23).
  Exceptions on this page: court injunctions against an RCA run in **días corridos**; procedural
  periods inside the Tribunal (e.g. the 10-día appeal) follow the Código de Procedimiento Civil
  (Ley 20.600 art. 47); LOSMA periods are hábiles (LOSMA arts. 56, 62; Ley 19.880 art. 25).
- **The RSEIA lags the law** (new RSEIA due by 2027-10-17, Ley 21.850 13º transitorio). Four
  conflicts, the law prevails: who may file a reclamación and against what (RSEIA arts. 77-78:
  the titular against a rejection or conditions, and PAC observers; Ley art. 20 inc. 1 and a:
  any interesado under Ley 19.880 art. 21, also against a favourable RCA); judicial review 30 días (RSEIA art. 81) vs **20** (Ley art. 20 e);
  reclamación decision counted from "la interposición del recurso" (RSEIA art. 81) vs from the
  day after the **last** recurso (Ley art. 20 d); the Comité "deberá solicitar siempre"
  sectoral reports on EIAs (RSEIA art. 79 inc. 1) vs "excepcionalmente … podrá" (Ley art. 20 c).
  Inside the law itself, arts. 29 and 30 bis also count PAC claims "desde la interposición".
- **An RCA takes effect when notified; appeals do not hold it back** (Ley 19.880 arts. 51, 57,
  applied by RSEIA art. 79; for PAC observers' claims Ley arts. 29, 30 bis say it outright: "no
  suspenderá los efectos"). What can stop it: a suspension ordered by the Director Ejecutivo or
  Comité on a reasoned request when compliance could cause irreparable harm (Ley 19.880 art.
  57); a Tribunal injunction; a reclamación decision that upholds the claim (effective only
  after the court deadline); an SMA temporary suspension with Tribunal authorisation (LOSMA art.
  3 g, h; Ley 20.600 art. 17 N° 4).
- **"Power plants > 3 MW" still applies**: the art. 10 c rewrite waits for the new RSEIA, which
  may not go below 3 MW (13º transitorio).
- **The SEIA reform bill is not law** (boletín 16552-12, Cámara, 2026-12-05): the Comité de
  Ministros still decides EIA appeals.
- The clock **stops** for the Adenda, a new PAC round and a new PCPI round (RSEIA arts. 92,
  96); not for agency reports.

## The master map

`D` = DIA, `E` = EIA. Each box names its article; details per phase below.

```mermaid
flowchart TD
    subgraph P0["0 · Before filing"]
        A0["Project idea or modification"] --> A1{"Listed type? Ley art. 10 · RSEIA art. 3<br/>Modification needing evaluation? RSEIA art. 2 g · Ley art. 10 last inciso"}
        A1 -->|"Unsure"| PERT["Consulta de pertinencia<br/>RSEIA art. 26 · answer copied to SMA"]
        PERT --> A1
        A1 -->|"No"| VOL{"Enter voluntarily? Ley art. 9"}
        VOL -->|"No"| SECT(["Sectoral permits only<br/>(outside the SEIA)"])
        A1 -->|"Yes"| ROUTE
        VOL -->|"Yes"| ROUTE
        SMAREQ["SMA requerimiento de ingreso, after an SEA report:<br/>no RCA, unassessed modification, fraccionamiento<br/>LOSMA art. 3 i-k"] --> ROUTE
        PDC["SMA compliance programme · court ruling"] --> ROUTE
        ROUTE{"Any art. 11 effect (ECC)?<br/>Ley art. 11 · RSEIA arts. 5-10"}
    end

    ROUTE -->|"No"| DIA["File DIA<br/>incl. applicable PAS and their requirements<br/>RSEIA arts. 19, 107"]
    ROUTE -->|"Yes"| EIA["File EIA<br/>incl. applicable PAS and their requirements<br/>RSEIA arts. 18, 107"]

    subgraph P1["1 · Filing and admission"]
        DIA --> OPT["Declare at filing: special regime (Ley art. 25 septies);<br/>E may request urgency (RSEIA art. 67)"]
        EIA --> OPT
        OPT --> ADM{"Admisibilidad · 5 días · RSEIA art. 31<br/>urgency decided with it"}
        ADM -->|"Fails"| INAD(["Resolución de inadmisibilidad"])
        ADM -->|"Passes"| PUB["Publicity, counted from admission:<br/>E extract in Diario Oficial + newspaper ≤ 10 días (art. 28)<br/>D monthly list in Diario Oficial + newspaper (art. 30)<br/>both: ≥ 5 local radio notices (art. 30 ter)"]
    end

    subgraph P2["2 · Evaluation (SEA coordinates; clock D 60 / E 120 días)"]
        PUB --> EV["OAECA + Gobierno Regional + municipalities report,<br/>OAECA also on each applicable PAS<br/>Ley arts. 8, 9 ter · RSEIA art. 107 · D 15 / E 30 días"]
        EV --> ET{"Early termination? (from admission)<br/>E first 40 días: relevant or essential information missing (art. 15 bis)<br/>D first 30 días: same, or needs an EIA (art. 18 bis)"}
        ET -->|"Yes"| TERM(["File returned · reposición 5 días, decided in 20"])
        ET -->|"No"| ICS{"Errors, omissions, inaccuracies<br/>an Adenda can cure?"}
        ICS -->|"Yes"| LOOP["ICSARA → Adenda (clock stopped)<br/>→ ICSARA complementario → Adenda complementaria<br/>E: one more if justified (RSEIA art. 43)<br/>25 septies: D one round only, E up to two"]
        LOOP --> ICE
        ICS -->|"No, or manifest breach,<br/>or no answer in time"| ICE["ICE published ≥ 5 días before the vote<br/>E: OAECA visan in 4 días, in parallel · RSEIA arts. 44, 56"]
        PUB -. "in parallel" .-> PAC["PAC · E always 60 días, halved under urgency (art. 29; RSEIA art. 67)<br/>D 20 días if ordered on request (art. 30 bis)"]
        PUB -. "EIA, indigenous groups directly affected" .-> PCPI["PCPI · ILO 169 · RSEIA art. 85"]
        PAC -.-> ICE
        PCPI -.-> ICE
        EV -. "proponent withdraws" .-> WD(["Desistimiento · Ley 19.880 art. 42"])
    end

    subgraph P3["3 · Qualification"]
        ICE --> VOTE{"Comisión de Evaluación (one region)<br/>or Director Ejecutivo (interregional)<br/>decides on the ICE only · art. 9 bis"}
        VOTE -->|"Blocked by a missing sectoral permit"| PERM["Agency required to issue it: E 15 / D 10 días,<br/>then deemed granted · arts. 15, 18<br/>(not the art. 161 pronouncement)"]
        PERM --> VOTE
        VOTE --> RCA{"RCA ≤ 10 días after the vote (RSEIA art. 59)<br/>notified on e-SEIA; on SEA website ≤ 5 días hábiles (art. 20 b)"}
        ICE -. "periods lapse with no decision" .-> SIL["Proponent denounces the delay;<br/>no decision within 5 días"]
        SIL --> SILC["Deemed approved: Director Regional or Ejecutivo<br/>certifies · Ley 19.880 art. 64 · Ley art. 19 bis"]
    end

    RCA -->|"Favourable"| PASG["PAS granted (pas-permits.md): issued inside the evaluation,<br/>conditioned on the RCA; mixtos: agency rules only<br/>on the non-environmental part · Ley 21.770 art. 4 · RSEIA art. 108"]
    SILC --> PASG
    PASG --> LIFE
    RCA -->|"Unfavourable"| DENY["Agencies must deny related permits,<br/>unless a later decision reverses the RCA · art. 24<br/>new filing once the challenge is final · art. 21"]
    RCA -. "either result; does not suspend" .-> APPEAL

    subgraph P4["4 · Appeals and courts"]
        APPEAL{"Reclamación within 30 días? · Ley art. 20"}
        APPEAL -->|"No one files"| FIRM(["RCA firm; conditions deemed accepted · art. 25"])
        APPEAL -->|"D"| DE["Director Ejecutivo · 30 días fatal"]
        APPEAL -->|"E"| CM["Comité de Ministros · 60 días fatal"]
        DE --> OUTC{"Rejected: RCA stands · upheld: RCA modified or<br/>reversed, effective after the court deadline ·<br/>no decision: deemed rejected by certificate (art. 20 g)"}
        CM --> OUTC
        OUTC -->|"within 20 días"| TA["Tribunal Ambiental · Ley 20.600 art. 17 N° 5 (N° 6: PAC observers)<br/>only those who filed the reclamación (art. 18 N° 5)<br/>may annul the act wholly or partly (art. 30)"]
        TA -->|"interlocutory rulings · 10 días"| CA["Corte de Apelaciones<br/>Ley 20.600 art. 26"]
        TA -->|"sentencia definitiva"| CS["Corte Suprema · casación en el fondo or en la forma,<br/>filed with the Tribunal · Ley 20.600 art. 26"]
    end

    OUTC -. "upheld: becomes favourable" .-> PASG
    OUTC -. "upheld: becomes unfavourable" .-> DENY

    subgraph P5["5 · Life of a favourable RCA and enforcement"]
        LIFE["RCA in force from notification:<br/>no agency may deny the environmental permits · Ley art. 24"] --> START{"Execution started within 5 años of notification?<br/>Ley art. 25 ter"}
        START -->|"No"| CAD(["SMA verifies the lapse; SEA declares caducidad<br/>Ley art. 25 ter · RSEIA art. 73"])
        START -->|"Yes"| SMA["SMA inspects RCA conditions; may suspend<br/>the RCA temporarily with Tribunal authorisation<br/>LOSMA art. 3 g, h · SNIFA"]
        SMA --> SANC["Sanction procedure · leve / grave / gravísima<br/>fines up to 1,000 / 5,000 / 10,000 UTA, closure, RCA revocation<br/>LOSMA arts. 36, 38, 39 · claim to the Tribunal in 15 días hábiles (art. 56)"]
        START -. "while executing: variables changed substantially,<br/>impact became significant, or climate change" .-> REV["RCA revisión by the SEA (RSEIA art. 74)<br/>ex officio or at request of proponent, directly affected or SMA<br/>Ley art. 25 quinquies · appealable under art. 20"]
        LIFE -. "new modification" .-> A0
    end

    TA -. "injunction: 30 días corridos, renewable, max 6 months" .-> LIFE
```

## Phase 0 · Before filing

| Question | Answer | Source |
|---|---|---|
| Must it enter? | Only if the project is a type in Ley art. 10, detailed with thresholds in RSEIA art. 3 (table in `entry.md`) | Ley arts. 8, 10 |
| A modification? | Enters when it is a "cambio de consideración" (RSEIA art. 2 g). **New, in force 2026-11-01:** a modification of a project with a favourable RCA, done in the same evaluated area, needs a new evaluation only if the magnitude or extent of impacts changes substantively; technological improvements alone never do. The future RSEIA will detail this | Ley art. 10 last inciso (Ley 21.850 art. 11 N° 1 b) |
| Unsure? | Consulta de pertinencia to the Director Regional or Ejecutivo; answer copied to the SMA. **Not in docs:** an answer deadline | RSEIA art. 26 |
| Indigenous peoples? | A proponent who must file an EIA for an RSEIA art. 7, 8 or 10 effect that affects indigenous groups, or who is unsure whether it does, may consult the SEA before filing on the requirements and the eventual consultation | RSEIA art. 27 |
| Who else pushes projects in? | SMA requerimiento de ingreso, each after an SEA report: project lacks an RCA it needed, an unassessed modification, fraccionamiento; an SMA-approved compliance programme; a court ruling | LOSMA art. 3 i, j, k; e-SEIA `razoningreso` (`systems-and-data.md`) |
| Splitting to dodge? | Prohibited; the SMA decides. Fraccionamiento in bad faith is also a **criminal offence**: presidio menor mínimo a medio and a fine of 100-1,000 UTM | Ley art. 11 bis; RSEIA art. 14; LOSMA art. 37 bis b |

## Phases 1-2 · Filing, admission and evaluation, in detail

The DIA and EIA flows with every deadline are SEA's own diagrams, redrawn in `procedure.md`.
This diagram adds what runs beside them.

```mermaid
flowchart LR
    ADM["Admitted"] --> OAECA["OAECA, GORE, municipalities,<br/>maritime authority report<br/>Ley arts. 8, 9 ter"]
    ADM --> PUBL["Publicity<br/>arts. 28, 30, 30 ter"]
    PUBL --> PACQ{"DIA: ≥ 2 organisations or ≥ 10 affected persons<br/>request PAC within 30 días,<br/>and project generates cargas ambientales?"}
    PACQ -->|"Yes: SEA may order it"| PACD["PAC 20 días · 10 if art. 18 ter"]
    PACQ -->|"No"| NOPAC(["No PAC on the DIA"])
    PUBL -->|"EIA"| PACE["PAC 60 días"]
    ADM --> IND{"Art. 7, 8 or 10 RSEIA effect<br/>directly affecting indigenous groups?"}
    IND -->|"Yes, and it is an EIA"| PCPI["PCPI (good faith, agreement or consent)<br/>RSEIA art. 85"]
    IND -->|"No, but in or near indigenous land"| MEET["Meetings: E 30 / D 20 días<br/>RSEIA art. 86"]
    PCPI --> ICE
    MEET --> ICE
    OAECA --> ICSARA["ICSARA"] --> ADENDA["Adenda<br/>(clock stopped)"]
    ADENDA --> SUB{"Adenda changes the project or<br/>its impacts substantively?"}
    SUB -->|"Yes"| NEWPAC["New rounds, clock stopped:<br/>E PAC 30 días and PCPI 30 días (RSEIA art. 92)<br/>D PAC 10 + up to 5 días, only if the DIA had PAC (RSEIA art. 96)"]
    SUB -->|"No"| ICE["ICE"]
    NEWPAC --> ICE
    PACD --> ANS["SEA answers every observation in the RCA;<br/>answers online ≥ 5 días before the vote"]
    PACE --> ANS
    ANS --> ICE
```

| Rule | What it does | Source |
|---|---|---|
| SEA's "rectoría técnica" (new) | The SEA leads the evaluation, may issue binding general instructions to the agencies, and **considers only agency pronouncements that are relevant, within the agency's competence and delivered on time** | Ley art. 81 a (Ley 21.850 art. 11 N° 9) |
| Special regime (new, opt-in at filing) | DIA: one clarification round only. EIA: up to two, the second exceptional and justified. After the last answer (or its deadline) the SEA writes the ICE. Agencies may not add new requirements or raise matters outside those rounds. Projects planned under a strategically assessed instrument get its environmental report recognised and shorter evaluations. **In force from 2026-11-01; the law sets no end date** | Ley art. 25 septies; Ley 21.850 noveno transitorio |
| Early termination | Declared by the Director Regional or Ejecutivo. EIA: relevant or essential information missing, only in the first 40 días. DIA: the same **or the project needs an EIA**, only in the first 30 días. Days count from admission: the filing "se entenderá presentado" when admitted. Afterwards the evaluation must be completed, though a DIA can still be rejected in the RCA for needing an EIA. Reposición 5 días, decided in 20 | Ley arts. 15 bis, 18 bis, 19; RSEIA arts. 32, 36, 48 |
| DIA rejected for needing an EIA | Allowed; since Ley 21.850 it must be a "resolución fundada" (same in the small-firm DIA route) | Ley arts. 19, 18 quáter a |
| Extension | Once: DIA + 30 días, EIA + 60 días | Ley arts. 16, 19 |
| Urgency | EIA only: evaluation period halved for calamity or essential services; requested with the filing, granted by the Director Ejecutivo together with admissibility; the PAC period is halved too | Ley art. 15; RSEIA art. 67 |
| Clarification rounds | Ordinary regime: ICSARA, then ICSARA complementario; an EIA may get one more "en casos debidamente justificados". The ICE is drafted at once on a manifest breach of environmental norms no Adenda can cure, or when the proponent does not answer in time | RSEIA arts. 37, 41, 43, 53-55 |
| Withdrawal | The proponent may withdraw (desistir) at any time; neither Ley 19.300 nor the RSEIA has its own rule | Ley 19.880 art. 42 |

## Phase 3 · Qualification

- The Comisión de Evaluación (one region) or the Director Ejecutivo (interregional) decides
  **only on the ICE**; anything else is an essential procedural defect (Ley art. 9 bis).
- If the decision is blocked because a sectoral permit is missing, the agency is required to
  issue it within 15 (EIA) or 10 (DIA) días; then it is deemed granted (Ley arts. 15, 18).
- Favourable, favourable with conditions, or unfavourable. The RCA is issued within 10 días of
  the vote (RSEIA art. 59). Notified through the SEA platform to the proponent and every
  observer, published on the SEA website within 5 días hábiles; from that publication the RCA
  is **presumed known by everyone**, which starts the appeal clock for third parties (art. 20 b).
- If the health authority does not issue the art. 161 pronouncement, there is no deemed
  grant: the Comisión or Director decides with what it has (RSEIA arts. 46, 58).
- Periods lapse with no decision (arts. 15, 16, 18, 18 ter, 19): the proponent denounces the
  delay to the authority, which must give a receipt; with no decision within **5 días** the
  application is deemed accepted, and the Director Regional or Ejecutivo issues a certificate
  on request, identifying the documents approved (Ley 19.880 art. 64; Ley art. 19 bis; RSEIA
  art. 66).

## Phase 4 · Appeals and courts (Ley 19.300 art. 20, as replaced by Ley 21.850)

```mermaid
flowchart TD
    R["RCA notified / published"] --> W{"Who appeals?"}
    W -->|"Proponent"| REC
    W -->|"PAC observer: only on own observations<br/>+ essential procedural defects"| REC
    W -->|"Interested party (Ley 19.880 art. 21):<br/>only direct effects + essential defects"| REC
    REC["Recurso especial de reclamación · 30 días<br/>all recursos decided in one act"] --> WHO{"Instrument"}
    WHO -->|"DIA"| DE["Director Ejecutivo · 30 días fatal"]
    WHO -->|"EIA"| CM["Comité de Ministros · 60 días fatal"]
    DE --> OUT{"Decided in time?"}
    CM --> OUT
    OUT -->|"No"| ASK["Claimant asks for a decision in 5 días"] --> CERT["Any party requests an automatic certificate<br/>in the e-expediente: recurso deemed rejected"]
    OUT -->|"Yes"| TA
    CERT --> TA["Tribunal Ambiental · 20 días<br/>only claimants who filed the reclamación,<br/>only on arguments raised there"]
    TA --> CAU["Injunction suspending the RCA:<br/>30 días corridos, renewable, 6 months max<br/>appeal to Corte de Apelaciones in 10 días"]
    TA --> CA["Corte de Apelaciones: inadmissibility, injunctions,<br/>evidence orders, rulings that end the case"]
```

| Rule | Source |
|---|---|
| Decision periods count from the day after the **last** reclamación filed | art. 20 d |
| The Director or Comité may ask the sectoral agencies for a report, exceptionally | art. 20 c |
| After a deemed rejection, the court deadline runs for everyone from the day after the certificate is published in the e-expediente | art. 20 g |
| A decision that upholds the reclamación (fully or partly) takes effect only once the deadline to challenge it in court has passed | art. 20 e |
| Against that decision: no invalidación (Ley 19.880 art. 53) and no art. 59 recurso; against the RCA, no administrative recurso on matters already heard by reclamación; aclaración or rectificación (Ley 19.880 art. 62) is always available | arts. 20 e, 24 bis |
| PAC observers whose observations were not properly considered: the reclamación does not suspend the RCA; decided in 60 días (EIA) or 30 días (DIA) | arts. 29, 30 bis |
| Standing before the Tribunal in these cases: only those who filed the reclamación under art. 20 | Ley 20.600 art. 18 N° 5 (Ley 21.850 art. 14) |
| Competent court: the Tribunal Ambiental where the project was evaluated. General claim against the decision under art. 20 or a revisión under art. 25 quinquies: art. 17 N° 5 (not amended by Ley 21.850). PAC observers' claims: N° 6 (replaced by Ley 21.850) | Ley 20.600 art. 17 N° 5, 6 |
| The Tribunal annuls the act wholly or partly when it upholds the claim; it may not set the discretionary content of the annulled act | Ley 20.600 art. 30 |
| Against the Tribunal: appeal to the Corte de Apelaciones in 10 días only for inadmissibility, injunctions and their renewals, the order to receive evidence, and rulings that end the case. Against the sentencia definitiva: only casación en el fondo (CPC art. 767) and en la forma (CPC art. 768 N° 1, 4, 6, 7, or a missing art. 25 requirement, or manifest breach of sana crítica), filed with the Tribunal for the Corte Suprema, with preference | Ley 20.600 art. 26 |
| Invalidación: the period is now **one year** (was two), and the claim against an invalidación decision excludes the RCA, so third parties cannot use invalidación to reach the Tribunal against an RCA | Ley 19.880 art. 53 (Ley 21.850 art. 4); Ley 20.600 art. 17 N° 8 (Ley 21.850 art. 14) |
| No reclamación within 30 días: the RCA is firm and the proponent is deemed to accept its conditions | art. 25 |
| Injunctions against an RCA: 30 días corridos, renewable "con citación" by reasoned ruling, at most 6 months from the grant including renewals; afterwards a new one only for grave and irreversible risk or manifest RCA breach, and for that the court weighs public and private interests, proportionality and the absence of a less burdensome measure. Appeal in 10 días, "solo efecto devolutivo", with preference | Ley 20.600 art. 24 (Ley 21.850 art. 14) |
| The Comité de Ministros meets at least 10 times a year; a reglamento will govern its procedure | art. 20 |

**Not in the texts read:** the remedy against the Corte de Apelaciones' own ruling on an
appealed interlocutory decision. Ley 21.850's published arts. 12-13 (compensation after an annulled RCA) depend on provisions
the Tribunal Constitucional struck: not an operative route (`reforms.md`).

## Phase 5 · Life of the RCA and enforcement

| Event | Rule | Source |
|---|---|---|
| Favourable RCA | No agency may deny the environmental permits; an unfavourable RCA obliges them to deny | Ley art. 24 |
| Lapse (caducidad) | A favourable RCA lapses if execution has not started **5 años** after notification. Not automatic: the SMA verifies the lapse and requires the SEA to declare it. Execution means acts or works "sistemático, ininterrumpido y permanente" towards construction; the proponent reports the first such act to the SMA. The SMA may also request caducidad for grave, repeated infringements | Ley art. 25 ter; RSEIA art. 73; LOSMA art. 3 l |
| Revisión | Only while the project is being executed. By the SEA, exceptionally, ex officio or at the request of the proponent, someone directly affected or the SMA, when monitored variables changed substantially or did not occur, a non-significant impact became significant, or climate change varied them substantively; hearing, agency reports, public information; appealable under art. 20, then Ley 20.600 art. 17 N° 5 | Ley art. 25 quinquies; RSEIA art. 74 |
| Modification | Back to phase 0 (art. 10 last inciso; RSEIA art. 2 g) | |
| Infringement classes | **Gravísima** (e.g. irreparable damage; an art. 10 project run outside the SEIA with an art. 11 effect), **grave** (e.g. repairable damage; an art. 10 project outside the SEIA otherwise; serious breach of RCA measures), **leve** (the rest) | LOSMA art. 36 |
| Sanctions | Written warning; fine of **1 to 10,000 UTA**; temporary or permanent closure; **revocation of the RCA**. Per class: leve, warning or fine up to 1,000 UTA; grave, revocation, closure or up to 5,000 UTA; gravísima, revocation, closure or up to 10,000 UTA. Closure and revocation always go to the Tribunal in consulta. Reposición within 5 días hábiles suspends the court deadline | LOSMA arts. 38, 39, 55, 57 |
| Prescription | 3 años from the offence, interrupted by notified charges | LOSMA art. 37 |
| Compliance programme | Within **10 días** of charges; approval suspends the procedure; compliance ends it; breach restarts it with up to **double** the fine (unless self-reported); barred for those who used a programa de gradualidad, were sanctioned by the SMA for gravísimas, or filed an earlier programme (except for leves) | LOSMA art. 42 |
| Challenging the SMA | Tribunal Ambiental within **15 días hábiles**; fines not payable while the claim runs; paying within 5 días hábiles without claiming cuts the fine by **25%** | LOSMA art. 56 |

Where each step leaves data: e-SEIA (filing to RCA), SNIFA (RCA register, inspections,
sanctions, compliance programmes), the Tribunales' dockets (`systems-and-data.md`,
`enforcement.md`).
