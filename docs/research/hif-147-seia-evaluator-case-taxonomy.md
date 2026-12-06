# HIF-147: case taxonomy, special needs and train/test split for the SEIA evaluator agent

Read-only investigation, 2026-12-06. "Train" and "test" here mean **in-context only**: train
cases go into the agent's context, whole or compressed; test cases are held out and scored.
There is no fine-tuning.

Confidence tags follow the corpus: **[official]**, **[second-hand]**, **[unverified]**, plus
**[proposal]** for the team's design in this report and **[measured]** for counts this
investigation computed from repo files. No personal data from `data/seia` is copied here: only
paths, document types and counts.

## Summary answer

1. **Phases.** The agent can emulate seven SEA acts. Each has a titular input and an SEA gold
   output in a real expediente: entry and typology, admisibilidad, ICSARA round 1, Adenda review
   leading to an ICSARA complementario, a third round (EIA only), the verdict (ICE recommendation
   and RCA), and appeals. **Today only ICSARA round 1 and Adenda review have labelled gold, and
   only for ST5** (125 round-1 and 46 round-2 observations). Kimal has a labelled 346-observation
   sample of round 1. Cerrillos and EDCSCL11 have the ICSARA documents but no labels. No case in
   our set is inadmissible, terminated early or rejected.
2. **Axes for picking context.** In order of evidence: instrument (DIA vs EIA, which sets the
   ICSARA chapter template and its size), the triggering typology component (RSEIA art. 3
   letter), the evaluating office (regional vs Dirección Ejecutiva), the commune (the
   municipality is the largest single source of ST5 observations), the regulatory regime in
   force at filing, and the special needs below. Urban vs rural has no case evidence; keep it as
   a flag.
3. **Special needs.** Ten are proposed, each with a trigger and evidence. Six are exercised by
   our cases: PAC, PAS, water and climate change, cultural heritage, fuel storage with
   emergency generators, and municipal land-use compatibility. Kimal adds Indigenous
   consultation (PCPI) and native vegetation. Field visits and staged execution (RSEIA art. 14)
   appear in ST5. Protected areas (SBAP) have no case. "Art. 11 ECC" goes into the base skill,
   since every DIA and EIA has that chapter. "High-voltage line" is a typology, not a special
   need.
4. **Cases.** All four are **closed in evaluation**, but only three are closed overall: Kimal
   still has 3 appeals "en trámite". ST5 is the typical, best-labelled DIA, so it is the round-1
   **test** case. Cerrillos and EDCSCL11 are DIA **train** cases. Cerrillos's DIA chapters are
   missing from the submodule, so it cannot be a test input. Kimal is a different class (an
   interregional EIA, 14 times ST5's size): keep it out of DIA contexts and use it later as the
   first EIA test case. More candidates: 26 "Data Center" DIAs on e-SEIA (18 approved), and the
   30,002-project inventory in `data/seed/seia`.
5. **Split.** Split by case, in time order (train filed before test). Train cases are extracted
   for every phase. A test case provides only the titular's document for the phase under test,
   and the SEA's answer stays private as held-out gold. **The biggest leakage risk is already in
   the repo.** The corpus files `gold-st5-*.md`, `benchmark-cases.md` §2 and
   `expediente-anatomy.md` describe ST5's actual observations. The similares package ships 171 ST5
   observation summaries (`data/problems/2161802015.json`), and `find_similars` excludes the
   subject only when it is built from an expediente id, never for a query, and applies no date
   cutoff.
6. **Format.** Use skills as Markdown with key front-matter (phase, instrument, typology,
   location, needs, regime) and case packs as one JSON per (case, phase). A per-fold
   `split.yaml` carries a denylist. Budgets: about 400 words for a case card, about 30 words per
   observation in a digest, about 1,500 words per skill. Packs are written in our own words,
   with no natural-person names or quotes. Verbatim texts and test gold stay in `data/seia`.

## 1. Phases: what the agent can emulate, inputs and gold, coverage today

Process facts are from `process-map.md`, `procedure.md` and `entry.md` **[official]**. The
document types per phase are from `expediente-anatomy.md` **[second-hand]**, read on ST5 only.

| # | Phase (SEA act) | Titular input | SEA gold output | Rule | Coverage today |
|---|---|---|---|---|---|
| P0 | Entry: must it enter, which typology letter, DIA or EIA; pertinencia | Project description, or a pertinencia request | Typology letter and "razón de ingreso" on the ficha; instrument; pertinencia resolution | Ley arts. 10, 11; RSEIA arts. 3, 26 | Labels for all 4 cases. The seed inventory has `LETRA_TIPOLOGIA`, `FORMA_PRESENTACION` and `VIA_EVALUACION` for 30,002 projects **[measured]**. One pertinencia (Cerrillos, 2022, after the RCA). **Trap:** labels follow the rules in force at filing; DS 17/2025 moved the ñ.3 threshold to ≥ 1,000 t (`benchmark-cases.md`, traps) |
| P1 | Admisibilidad (5 días) | DIA/EIA as filed | Resolución de admisibilidad or inadmisibilidad | RSEIA art. 31 | All 4 admitted: **no negative example**. Seed: 4,250 DIAs and 130 EIAs "No Admitido a Tramitación", status only, no documents **[measured]** |
| P1b | Early termination (DIA first 30 días, EIA first 40) | Admitted filing | Resolution returning the file | Ley arts. 15 bis, 18 bis | **No case.** Whether seed status "No calificado" (627 DIAs, 54 EIAs) means early termination is **not in corpus** |
| P2a | **ICSARA round 1** | DIA/EIA as filed (form, chapters, annexes) | ICSARA: observations by chapter. Upstream, the agencies' pronouncements (con observaciones / conforme / no participación) | RSEIA arts. 37-38, 50 | **ST5:** 125 observations, labelled (`gold/st5-icsara1.csv`: detectable vs judgement, kind) and attributed (`gold/st5-attribution.csv`, 16 letters). Texts are private (`data/seia/gold/st5-icsara-observations.csv`). **Kimal:** 1,697 observations; 346-sample labelled (`gold/kimal-icsara1.csv`). **Cerrillos, EDCSCL11:** ICSARA as signed HTML/XML (`docs/<id>/evaluacion/037_*`, `035_*`), unlabelled |
| P2b | **Adenda review, leading to ICSARA complementario or ICE** | Adenda (and annexes) answering the ICSARA | ICSARA complementario (items linked to round 1, PAC threads, new items); agency pronouncements on the Adenda | RSEIA arts. 40-41, 52-53 | **ST5:** 46 items labelled (`gold/st5-icsara2.csv`); 125 answer statuses (`gold/st5-adenda-answers.csv`); pointer check (`gold/st5-pointer-check.csv`). **Cerrillos:** Adenda, ICSARA complementario (`070_*`) and Adenda complementaria present, unlabelled. **Kimal:** ICSARA complementario (1,391 items) and Adenda forms on the private `origin/main` only (not checked out here), unlabelled. EDCSCL11: none (withdrawn) |
| P2c | Third round (EIA, "casos debidamente justificados") | Adenda complementaria | Another ICSARA complementario | RSEIA art. 43 | No benchmark case. The seed EIA Parque Terra (2147933035) has 3 ICSARA rows in its index **[measured]**, with no documents |
| P3 | **Verdict**: ICE recommendation, then RCA (favourable, with conditions, unfavourable) | Whole file after the last Adenda | ICE; RCA; Comisión act | RSEIA arts. 44, 56, 59; Ley art. 9 bis | ICE and RCA present for Cerrillos (`090_*`, `094_*`) and ST5 (`112_*`, `113_*`); for Kimal on private `origin/main` (`355_*`, `428_*`). All are favourable: **no rejection example.** Seed: 1,192 DIAs and 73 EIAs "Rechazado" **[measured]** |
| P3b | PAC decision (DIA) | DIA plus citizens' requests | Resolution opening or refusing PAC | Ley art. 30 bis; RSEIA art. 94 | Cerrillos refused (with a reposición rejected); ST5 opened; EDCSCL11 requested with no resolution in the file |
| P4 | Appeals and courts | RCA plus recurso | Resolution of the recurso; ruling | Ley art. 20; Ley 20.600 art. 17 | Cerrillos: invalidación rejected, then a Tribunal ruling partially annulling the RCA (`docs/2143763121/judicial/`, `recursos/`). Kimal: 5 recursos, 2 rejected and 3 en trámite. This phase is out of scope for an evaluator agent; a separate agent would handle it |

The user's two use cases map onto **P2a** (filing in, round-1 observations out) and **P2b**
(Adenda in, round-2 observations or a verdict out). For P2b the verdict is binary in practice:
"another round" (an ICSARA complementario) or "ready for ICE". The ICE recommendation follows
as P3.

**Regime trap [official, `process-map.md`].** For filings after 2026-11-01 that opt into the
Ley 21.850 special regime (art. 25 septies), a DIA gets **one round only** and an EIA at most
two. In that regime the answer to an Adenda review on a DIA is always the ICE. Every case we
hold predates the regime.

**Label caveat [second-hand].** The ICSARA is what the SEA asked, not everything it should have
asked. The Segundo Tribunal Ambiental annulled part of Cerrillos's RCA because climate-change
effects on the Acuífero Santiago Central were not assessed. It also rejected the air,
heritage, road and water-treatment grounds (`benchmark-cases.md` §1). Score the agent against
the ICSARA. Report an extra prediction that matches a court finding separately, not as a false
positive.

## 2. Axes for picking context

| Axis | Values | Why it changes what the SEA asks | Evidence |
|---|---|---|---|
| **Instrument** | DIA, EIA | Different content (an EIA adds line base, impact prediction, mitigation and monitoring: RSEIA arts. 18-19), different ICSARA chapters (DIA: 11 chapters; Kimal's EIA ICSARA: 17), different deadlines, PAC always for an EIA, PCPI practically EIA-only | `procedure.md` [official]; `expediente-anatomy.md`, `gold-kimal-icsara1.md` [second-hand]. Size: 125 vs 1,697 observations. PAS plus line base are 39% + 17% of Kimal's ICSARA |
| **Typology component** (RSEIA art. 3 letter) | e.g. b.1 line, ñ.3 fuel storage, c power plant | The **component** that triggers entry decides which agencies speak and which PAS apply. A data centre enters through its diesel (ñ.3) or its line (b.1), not as "a data centre" | `benchmark-cases.md`, traps [official facts]. Similares scores exact typology 35 and same letter 20 (`weights.py`, ADR-0023) |
| **Evaluating office / scale** | regional (Comisión de Evaluación) vs interregional (Director Ejecutivo) | Interregional means agency fan-out across regions (Kimal: 118 agencies, 6 GOREs, 37 municipalities, against ST5's 16 round-1 letters), and a different decision-maker | `benchmark-kimal-lo-aguirre.md` [second-hand; e-SEIA facts official]; `actors.md` [official] |
| **Region** | 16 regions plus Interregional | Regional plans (ICSARA chapter 8), the regional Comité Técnico, the GORE (17 ST5 observations). Seed: RM 5,192 projects, X 3,977, XI 2,620 **[measured]** | `gold-st5-attribution.md` [second-hand] |
| **Commune** | e.g. Pudahuel, Cerrillos, San Bernardo | The municipality is ST5's **largest single source: 36 of 125** observations. PLADECO and territorial compatibility are ICSARA chapters 7 and 9 | `gold-st5-attribution.md` [second-hand]. Similares: same commune 25, same region 15 |
| **Regulatory regime at filing** | e.g. pre-DS 30/2023; DS 30/2023 to DS 17/2025; DS 17/2025 to Ley 21.850; Ley 21.850 | Thresholds, rounds and appeal routes change: ñ.3 threshold, 25 septies, art. 17 N° 8 closed for RCAs | `benchmark-cases.md`, `process-map.md` [official] |
| **Urban vs rural** | inside or outside urban limits | Plausibly changes the questions (PAS 160 for rural land; road impact; municipal plan). **No case evidence** beyond Kimal holding PAS 160 | `pas-permits.md` [unverified]. Keep it as a flag, not a key |

[proposal] The primary context key is `(phase, instrument, typology_letter)`. Location
(`sea_office`, `region`, `comuna`) and needs are secondary keys that add skills to the context
without replacing the primary ones.

## 3. Special needs (trigger, evidence, cases)

"Exercised" means the case's documents show the need. The ICSARA chapter or agency counts are
ST5 round 1 unless stated.

| Need (proposed id) | Trigger | Evidence | Cases |
|---|---|---|---|
| `pac` Citizen participation | EIA: always. DIA: ≥ 2 organisations or ≥ 10 directly affected persons request it within 30 días **and** the project generates cargas ambientales (Ley art. 30 bis). A substantive Adenda change reopens PAC (RSEIA arts. 92, 96) | `participation.md` [official]. ST5's round 2 has a PAC chapter of 20 items, and answers to citizens must be self-contained (`gold-st5-adenda.md` [second-hand]) | ST5 (opened); Cerrillos (refused); EDCSCL11 (requested, no resolution); Kimal (PAC plus reopening); seed Parque Terra (Adenda sent to PAC) |
| `pcpi` Indigenous consultation, or art. 86 meetings | An RSEIA art. 7, 8 or 10 effect directly affecting Indigenous groups (EIA). In or near Indigenous land with no such effect: meetings only (E 30 / D 20 días) | `participation.md` [official]; Kimal PCPI ran 504 days (`benchmark-kimal-lo-aguirre.md`) | Kimal only. CONADI and ECMPO layers exist (`geodata/environment-seia.md` [second-hand]) |
| `pas:<family>` Sectoral permits | Each applicable PAS, RSEIA arts. 111-161, filed with its requirements (RSEIA art. 107). Families by grantor: health 138-142 and 161, CONAF 148-151, DGA 156-157, CMN 132, rural land 160 | `pas-permits.md` [unverified]. ICSARA chapter 3: ST5 1 observation; Kimal 654 (39%), mostly CONAF field findings | ST5 (140, 142, 161); Kimal (12 PAS: 132, 138, 140, 142, 148-151, 153, 156, 157, 160) |
| `water-climate` Water use, aquifer, climate change | Groundwater or cooling-water use; an aquifer under restriction; the SEA's climate-change guide (2024) | Cerrillos: the only ground the Tribunal upheld (climate change and the Acuífero Santiago Central), plus a DGA aquifer report before the ICE. ST5: DGA in 19 observations; a water balance missing; a sanitation-feasibility certificate asked by 6 bodies | Cerrillos, ST5 (EDCSCL11: DGA pronounced, unlabelled). Layers: SHAC aquifers, restriction zones, scarcity decrees (`geodata/water.md` [second-hand]) |
| `heritage` Cultural and palaeontological heritage (CMN) | Excavation or works on archaeological or palaeontological ground (PAS 132); Ley art. 11 f | CMN pronounced in all three DIAs (`benchmark-cases.md`). ST5: 4 CMN observations; palaeontological monitoring was **reiterated** in round 2 and "ran through both rounds" (`gold-st5-icsara1.md`, `gold-st5-adenda.md`). Cerrillos's heritage ground was rejected by the court | ST5, Cerrillos, EDCSCL11, Kimal (PAS 132) |
| `fuel-generators` Fuel storage and emergency generators | Flammable storage under ñ.3 (≥ 1,000 t since DS 17/2025); diesel generators | Triggering typology for ST5 and EDCSCL11. ST5 contingency chapter: 9 observations, 3 detectable. The court examined generator air emissions in Cerrillos (rejected). ST5's GORE letters asked for emissions compensation under a PPDA (`gold/st5-attribution-items.csv`, topics) | ST5, EDCSCL11, Cerrillos |
| `land-use-municipal` Land-use compatibility, PLADECO, roads | Urban site with an active municipality; ICSARA chapters 7 and 9; road impact | Pudahuel 36 of 125 observations; SEREMI Transportes 7; SEREMI MOP 7 (`gold-st5-attribution.md`). Road impact was a (rejected) court ground in Cerrillos | ST5, Cerrillos |
| `biodiversity` Native vegetation and fauna | Felling or intervention of native forest or xerophytic formations; protected species (PAS 146-151); offsets | Kimal: CONAF field findings dominate chapter V; a biodiversity offset plan (Anexo 7-1) was not published on e-SEIA. ST5: SAG PAS 146 reptiles, CONAF (1 each) | Kimal (strong); ST5 (weak) |
| `staged-execution` Staging and fraccionamiento | Project built in stages or modules; RSEIA art. 14 (splitting prohibited, genuine stages allowed) | ST5: the form says "no stages" and the description says four. The observation cites art. 14, and the gold labels it a detectable internal contradiction (`gold-st5-icsara1.md`, `expediente-anatomy.md`) | ST5 (modular data centres are a natural fit) |
| `field-visit` Field visit by the evaluators | Acta de terreno in the index | ST5 round-1 field-visit findings are labelled `expert_judgement`: they cannot be predicted from the filing | ST5 only. **Use it as a scoring flag**: exclude field-visit observations from the recall target, or score them separately |

**Dropped or moved:**
- **Art. 11 ECC** goes to the base skill: every DIA must justify the absence of ECC (ST5 chapter
  4: 16 observations) and every EIA has an art. 11 chapter (Kimal VII: 105).
- **High-voltage line** goes to the typology axis (b.1): Cerrillos (2×110 kV), Kimal (HVDC).
- **Protected areas / SBAP / art. 11 d** stays as a candidate with **no case**. Layers exist
  (SNASPE, Ramsar, urban wetlands: `geodata/environment-seia.md`), and PAS 150 needs an SBAP
  report (`pas-permits.md`).
- **Procedural regimes** (25 septies, urgency, conformity certification) go to the `regime`
  key, not to needs. No case.
- **DGAC / aviation** (1 ST5 observation) is too thin to justify a skill.

## 4. Case selection

### Proposed criteria [proposal]

**Closed** (each condition is checkable):
1. Evaluation in a terminal state in the inventory: `ESTADO_EVALUACION` ∈ {Aprobado,
   Rechazado, Desistido, No Admitido a Tramitación, Abandonado, Caducado, Renuncia RCA}
   (`data/seed/seia/proyectos_seia.csv`).
2. For the phase under test, **both** the titular input and the SEA gold are in our store
   (`data/seia/index.csv` rows for the input and output document types).
3. For P3 and P4 only: no recurso "en trámite" on the appeals tab.

**Typical** (within its class, instrument × typology letter × office):
1. Number of ICSARA rounds equals the class mode. The count comes from the "Informe
   consolidado de solicitud" rows in the document index, as `hif_similares.predict` does with
   `Hito.ICSARA_1/2`.
2. The outcome is the class majority. For the 26 data-centre DIAs that is approved (18 of 26,
   `benchmark-cases.md`).
3. The round-1 ICSARA size is within the class's interquartile range. This needs more mined
   cases to compute.
4. No extraordinary event that dominates the file (a court annulment, PCPI in a DIA class).
5. Filed under the same regime as the other cases in its fold.

### Judgement on the four cases

| Case | Class | Closed? | Typical? | Phases with input + gold in store | Needs exercised | Role |
|---|---|---|---|---|---|---|
| **ST5** 2161802015 | DIA, ñ.3, RM (Pudahuel), regional, 2024 | Yes: approved (RCA 2025-04-30), no appeals tab | **Yes** for its class: 2 rounds, approved. Atypical: PAC opened for a DIA; 4 suspension extensions (253 of 368 days suspended) | P2a: DIA chapters (10 PDFs plus form XML), ICSARA, labels. P2b: Adenda, ICSARA complementario, labels. P3: ICE, RCA | pac, fuel-generators, water-climate, heritage, land-use-municipal, staged-execution, field-visit, pas:health | **Round-1 test** (primary fold); round-2 test later |
| **Cerrillos** 2143763121 | DIA, b.1, RM (Cerrillos, San Bernardo), regional, 2019 | Evaluation closed (RCA 127/2020). Overall closed by renuncia (2024) | Evaluation typical (2 rounds, approved). Afterlife atypical (the only DC with a court annulment and renuncia, 1 of 26) | P2a: **DIA form only** (HTML/XML of about 50 KB; chapters absent, "annex attachments held back", `benchmark-cases.md`) plus ICSARA. P2b: Adenda, ICSARA complementario, Adenda complementaria. P3: ICE, RCA. P4: ruling | water-climate (strong), heritage, land-use-municipal, fuel-generators, pac (refused) | **Train** for round 1 and round 2. It cannot be a round-1 test until its DIA chapters are fetched |
| **EDCSCL11** 2152236746 | DIA, ñ.3, RM (San Bernardo), regional, 2021 | Yes: desistido 4 weeks after the ICSARA | Withdrawal is common (6 of 26 DCs; 4,120 of 28,408 DIAs in the seed **[measured]**), so it is a typical negative path | P2a: DIA as a 1.3 MB e-SEIA page (whether it holds full chapter text is **not verified**) plus ICSARA. No P2b or P3 | fuel-generators, pac (requested), heritage and water (agencies pronounced; unlabelled) | **Train** for round 1; second test fold |
| **Kimal - Lo Aguirre** 2160211381 | EIA, b.1, interregional, 2023 | Evaluation closed (RCA 2025-11-13). **Not closed overall**: 3 recursos en trámite | **Atypical** even among EIAs: 1,697 round-1 observations, 448 documents, 17-month PCPI. Its round-1 sample is labelled | P2a: EIA chapters as PDFs, ICSARA (on the private `origin/main`; the local submodule pointer `35c5570` lacks `docs/2160211381`). 139 attachments total about 7.4 GB, and 2 annexes the evaluators read are not on e-SEIA. P2b: ICSARA complementario, Adenda forms. P3: ICE, RCA | pcpi, pac (reopened), pas (12), biodiversity, heritage | **Not in any DIA context.** Future EIA test (b.1 class), and a source for the `pcpi`, `pas:conaf` and `interregional` skills |

**Gaps in the set:** no rejected case, no inadmissible case, no early termination, no EIA train
case of the same class as Kimal, no case outside the RM for DIAs, and no case under DS 17/2025
or Ley 21.850. Three cases also cannot support an estimate of class statistics.

### Where more candidates come from

| Source | What it gives | Use |
|---|---|---|
| `data/seed/seia/proyectos_seia.csv` (public ArcGIS snapshot, 2026-12-02, 30,002 rows) | Instrument, typology letter, region, commune, status, filing and qualification dates, investment. No rounds, no documents | Candidate pool and class base rates. Filed ≥ 2018 and closed: 2,828 DIAs approved, 1,147 withdrawn, 798 not admitted, 116 rejected; 157 EIAs approved **[measured]**. Approved DIAs since 2018 by letter: c 844, h 573, i 320, o 232, b 222, ñ 144 **[measured]** |
| e-SEIA search, "Data Center" (`benchmark-cases.md`) | 26 DIAs: 18 approved, 6 withdrawn, 1 not admitted, 1 renounced | **The fastest way to grow the ST5 class**: more approved RM data-centre DIAs as train cases, and a not-admitted one for P1 |
| `data/seed/seia/expedientes/expediente_2147933035_*` (Parque Terra) | EIA, letter c, Antofagasta, approved 2023. Full document index (126 rows) with 3 ICSARA rows and an Adenda sent to PAC; artefact metadata, no documents | First EIA candidate outside the DIA class (P2c third-round example) |
| `packages/similares` on `origin/dev` | Only the same three DIAs (`data/expedientes/*.json` timelines; `data/problems/*.json`: ST5 171 problems, Cerrillos and EDCSCL11 0, "level none") | No new cases. Usable as the train-case retriever, after the leakage fixes in §5 |
| e-SEIA search form (`systems-and-data.md` [official]) | Filters: `tipoPresentacion`, `projectStatus[]`, `id_tipoexpediente[]` (209 typologies), `razoningreso[]`, region, commune, dates | Query for closed, same-class candidates. The form answers browsers only (POST; scripts get HTTP 500) |
| `infofirma.sea.gob.cl` / `firma.sea.gob.cl` (`data/seia/README.md`) | Signed ICSARA, ICE and RCA served to an honestly identified script | Cheap gold for new train cases. The titular's chapters and annexes still need the manual `walk` |
| Pertinencia search, monthly reports, SEA guides (`systems-and-data.md`) | Pertinencia answers (P0); base rates; guides for data centres (2026), climate change (2024), birds and bats on lines (2026) | Sources for **skills**, not cases |

## 5. Train/test split and data extraction

### Split rule [proposal]

- **Unit = whole case.** A case is train or test for a fold, never both. No split by
  observation inside one ICSARA, because observations of one case share facts.
- **Time order.** Every train case was filed before the test case. This mirrors what the SEA
  could know. The primary fold satisfies it: Cerrillos (2019) and EDCSCL11 (2021) come before
  ST5 (2024).
- **Same class.** Train cases share the test's instrument, and preferably its typology letter
  and office.
- **Folds.** With 3 DIAs, use leave-one-case-out with one primary fold:
  - F1 (primary): train Cerrillos + EDCSCL11, test ST5.
  - F2: train ST5 + Cerrillos, test EDCSCL11. This breaks time order; report it separately.
  - F3 is not possible: Cerrillos lacks DIA chapters.
- **Order the user chose.** Round 1 (P2a) is tested thoroughly first. Round 2 (P2b) starts only
  after round 1 passes its bar. Round 2 F1: train Cerrillos (Adenda plus ICSARA complementario),
  test ST5 (Adenda in, the 46 items as gold).

### What to extract, per phase

| Phase | From a **train** case (goes into context) | From a **test** case: prompt | From a **test** case: held-out gold (never in context) |
|---|---|---|---|
| P2a round 1 | Case card (facts below) plus a round-1 digest: per ICSARA chapter, one line per observation (≤ 30 words, own words). Each line carries a category (`missing` / `wrong` / `inconsistent` / `clarify-or-study`, mapped from `detect_kind` and `expert_judgement`), the agency code, and the filing locator it cites | The DIA/EIA **as filed**: form XML plus chapter texts (plus annex list). Nothing dated after filing | ICSARA observations (private text); `gold/st5-icsara1.csv` labels; attribution |
| P2b round 2 | Round-1 digest **plus** an Adenda answer digest (status per observation: complete / partial / deflected / missing) plus a round-2 digest (items, `parent_obs_id`, thread: linked / PAC / new) plus the verdict (another round or ICE) | Round-1 ICSARA (it is part of the record at that point) plus the Adenda as filed (answers plus corrected chapters plus PAC annex) | ICSARA complementario items; `gold/st5-icsara2.csv`, `st5-adenda-answers.csv`, `st5-pointer-check.csv`; the fact that a round 2 happened |
| P3 verdict | ICE recommendation and the main RCA conditions, summarised | The file up to the last Adenda complementaria | ICE recommendation; RCA outcome |

**Case card fields** [proposal]: `id_expediente`, instrument, typology letter(s), triggering
component, region, communes, office, filing date, regime, investment band, outcome, rounds,
needs, PAS list, the main components in figures (e.g. litres of diesel, kV), and agencies that
pronounced. Names of natural persons are never included. The titular and consultant appear
only as an opaque hash, for leak checks.

**User's categories mapped to the existing taxonomy** (`gold-st5-icsara1.md`): "faltó X dato"
is `missing_mandatory`; "información errónea" is `other` (wrong, stale or leftover);
"inconsistencia" is `internal_contradiction` or `cross_chapter_mismatch`. The
`expert_judgement` rows (99 of 125 in ST5) are clarifications, studies and voluntary
commitments. Score recall on the **26 detectable** rows and on the 99 judgement rows
separately. Exclude field-visit observations from recall.

### Leakage paths and controls

| Path | Where it is today | Control [proposal] |
|---|---|---|
| **Corpus files describing the test case's observations** | `gold-st5-icsara1.md`, `gold-st5-adenda.md`, `gold-st5-attribution.md`, `gold-st5-pointer-check.md`, `benchmark-cases.md` §2 (ICSARA counts, chapters), and `expediente-anatomy.md`: it lists actual ST5 observations (two useful lives, the stage contradiction, water balance). `gold-kimal-icsara1.md` does the same for Kimal | Never load corpus `gold-*` files or the case sections into the agent. Skills are written from **train cases only** and record `derived_from_cases`. A test checks that no skill used in fold F derives from F's test case |
| **Similar-projects tool returning the test case** | `find_similars` excludes `subject.id_expediente`, but `subject_from_query` sets it to `None` (`matching.py`). A query with the test's commune and typology returns the test case itself. `service.similar_projects` then loads its `problems` (ST5: 171 summaries, `data/problems/2161802015.json`) | The agent's tool wrapper takes the fold's denylist and drops denied ids **after** the call. It also passes a `filed_before` cutoff, which `find_similars` lacks today (no date filter): add the cutoff in the wrapper, or as a parameter (an ADR-0023-level change, since tests pin the ladder) |
| **Time** | Train cases filed after the test; agency letters indexed after the ICSARA. Dates are upload dates, not letter dates (`gold-st5-attribution.md`) | Train cases must be filed before the test's filing date. For P2a, the test prompt holds only documents dated ≤ filing. Agency pronouncements are gold-side, not prompt |
| **Later documents of the same case** | The Adenda restates every observation by number (`gold-st5-adenda.md`); the ICE and RCA summarise the evaluation | For a P2a test, never include the Adenda, ICE or RCA. For P2b, the round-1 ICSARA is allowed (it is part of the record), but not the ICSARA complementario, ICE or RCA |
| **Same titular or same consultant** | Titulars differ across the 3 DIAs. Consultants are **not in corpus** | Record a titular and consultant hash on each case card. A fold may not put a test case's titular or consultant in its train set |
| **Same commune / office** | Cerrillos and EDCSCL11 share San Bernardo; all 3 share SEA RM | This is the class signal, not leakage. Keep it |
| **The agent's own instructions** | The planned agent `.md` will contain a worked example | Use a train case (Cerrillos) or a synthetic case for the example, never ST5 |

## 6. Context pack format

### Layout [proposal]

Public part, in own words, under the agent's folder (path set by the agent design):

```
<agent_dir>/context/
  skills/
    base/evaluator-core.md            # glossary, ICSARA chapter templates (DIA 11, EIA 17), label taxonomy, art. 11 justification
    phase/p2a-icsara1-dia.md          # how round 1 is built for a DIA
    phase/p2a-icsara1-eia.md
    phase/p2b-adenda-review.md        # threads, reiterations, PAC self-contained answers, pointer checks
    phase/p3-verdict.md
    class/dia-n3-fuel-storage.md
    class/dia-b1-line.md
    class/eia-b1-interregional.md
    location/sea-rm.md                # regional office, Comité Técnico, GORE RM
    location/comuna-<slug>.md         # only when ≥ 1 train case gives evidence
    needs/pac.md  needs/pcpi.md  needs/pas-health.md  needs/pas-conaf.md
    needs/water-climate.md  needs/heritage.md  needs/fuel-generators.md
    needs/land-use-municipal.md  needs/staged-execution.md  needs/biodiversity.md
  cases/<id_expediente>/
    card.json
    p2a.train.json                    # round-1 digest
    p2b.train.json                    # answers + round-2 digest + verdict
  splits/
    r1-f1.yaml                        # train ids, test ids, denylist, filed_before, budget
```

Private part, in `data/seia` only: verbatim observation texts, test gold, and test prompts
assembled from the titular's documents. A test harness reads them at run time. They are never
committed to the public repo and never stored in `<agent_dir>/context/`.

### Skill front-matter (keys for selection) [proposal]

```yaml
id: needs/water-climate
phase: [p2a, p2b]                 # or [any]
instrument: [DIA, EIA]
typology: [any]                   # or e.g. ["ñ.3", "b.1"]
location: {sea_office: any, region: any, comuna: any, urban: any}
needs: [water-climate]
regime: ["pre-DS17/2025"]         # rules the skill was written under
derived_from_cases: [2143763121]  # leak check: must not intersect the fold's test ids
sources: [".agents/skills/corpus/seia/benchmark-cases.md#1", "SEA guía cambio climático 2024"]
confidence: second-hand
max_words: 1500
```

### Case pack schema [proposal]

```json
{
  "id_expediente": "2143763121",
  "phase": "p2a",
  "split_role": "train",
  "card": {"instrument": "DIA", "typology": ["b.1"], "trigger_component": "2x110 kV line",
           "region": "RM", "comunas": ["Cerrillos", "San Bernardo"], "office": "SEA RM",
           "filed_on": "2019-07-17", "regime": "pre-DS30/2023", "outcome": "Aprobado; RCA renounced",
           "rounds": 2, "needs": ["water-climate", "heritage", "land-use-municipal", "pac"],
           "pas": [], "titular_hash": "…", "consultant_hash": null},
  "observations": [
    {"chapter": 1, "theme": "descripcion_proyecto", "category": "inconsistent",
     "agency": "dga", "locator": "dia-cap1#…", "summary": "≤30 words, own words, no names"}
  ],
  "outcome_next": "icsara_complementario",
  "provenance": {"source_rows": [37], "extracted_on": "…", "extractor": "…"}
}
```

`theme` reuses `hif_similares.themes.Theme` (the 11 DIA ICSARA chapters) so the two packages
share one vocabulary. EIA chapters need an extension (Kimal I-XVII).

### Size budget [proposal]

| Item | Budget | Basis |
|---|---|---|
| Case card | ≤ 400 words | Facts only |
| Observation line | ≤ 30 words | ST5 round 1 at 125 lines is about 3,750 words. Kimal (1,697) must be aggregated by chapter, with a capped sample (e.g. the labelled 346) |
| Skill | ≤ 1,500 words | One page an evaluator reads |
| Whole context, excluding the test filing | ≤ about 25,000 words: base + phase + class + ≤ 4 needs + ≤ 3 train cases | Leaves room for the filing. The Velum Labs model's context window is **not in corpus**; set the number once known |
| Test filing (prompt) | Per chapter | ST5's 10 chapter PDFs total about 36 MB as files (`expediente-anatomy.md`). Feed them chapter by chapter in the agent loop, matching the ICSARA's chapter structure |

### Privacy rule [proposal, from the brief and `data/seia/README.md`]

Packs and skills in the public repo hold own-words summaries, ids, codes and locators only:
- no names, e-mails or phones of natural persons;
- no quoted document text;
- titulars and consultants as hashes.

This is the rule the corpus gold CSVs already follow ("ids, labels and locators only"). Anything
verbatim, and all test gold, stays in `data/seia`. Note a tension to settle with a person:
`AGENTS.md` rule 4 cites ADR-0024 ("all project data is public"), while `data/seia/README.md`
says the submodule must stay private and its contents must never be copied. This report follows
the stricter README.

## Conclusions and prioritized recommendation

1. **Round-1 fold F1.** Train: Cerrillos and EDCSCL11, as compressed round-1 digests plus case
   cards. Test: ST5 (DIA as filed in; 125 observations as gold; recall on the 26 detectable and
   99 judgement rows reported separately; field-visit rows excluded). Keep Kimal out of the DIA
   context.
2. **Close the leaks before the first run.**
   - A denylist wrapper around `similar_projects` that drops the test ids and adds a
     `filed_before` cutoff.
   - Skills that never draw on `gold-st5-*.md`, `benchmark-cases.md` §2 or
     `expediente-anatomy.md`.
   - An agent `.md` example built from Cerrillos, not ST5.
3. **Extract next, in order:**
   - (a) Cerrillos and EDCSCL11 round-1 digests from their ICSARA HTML/XML (`037_*`, `035_*`),
     labelled with the ST5 rule. Today these two have no labels (`problems` "level none").
   - (b) ST5 test prompt assembly from `docs/2161802015/evaluacion/002_*` (form XML plus 10
     chapters), private.
   - (c) Cerrillos DIA chapters (missing; manual `walk`), which unlocks fold F3 and round-2
     training.
   - (d) 3 to 5 more approved RM data-centre DIAs from the 26 on e-SEIA, ICSARA via
     `firma.sea.gob.cl` and chapters by hand. This gives the class enough cases to define
     "typical".
   - (e) One rejected and one not-admitted DIA, for the negative verdicts.
4. **Round 2 only after round 1 passes.** Train on Cerrillos (Adenda plus ICSARA complementario,
   to be digested). Test on ST5 (46 labelled items, answer statuses, pointer check).
5. **Later.** EIA class: check out the private `origin/main` (Kimal docs) and use Kimal as the
   first EIA test, with Parque Terra (seed, documents to fetch) as its first EIA train candidate.
   Tag every pack with `regime`, so cases filed before DS 17/2025 and Ley 21.850 are not used to
   judge filings under the new rules.

**Not in corpus:**
- the consultants of each case;
- why EDCSCL11 withdrew;
- what seed status "No calificado" means;
- the Velum Labs model's context size;
- whether EDCSCL11's 1.3 MB DIA page holds full chapter text;
- whether the RM is formally declared saturated (only a PPDA mention in ST5's GORE items).
