# Gold labels: ST5 round-1 ICSARA, which observations were catchable before filing
- Sources: https://seia.sea.gob.cl/archivos/2024/06/03/a3c_1717472866_DFE4ECFC-ED94-4467-BB66-5E396EEE24D2.pdf, https://firma.sea.gob.cl/publicaciones/2024/12/17/1734398125_2163899797, https://infofirma.sea.gob.cl/DocumentosSEA/getXmlFile?docId=2024/04/11/9b0b-9401-4843-b194-9a297aa4f986
- Last verified: 2026-12-05
- Confidence: second-hand


Observation-level ground truth for the benchmark (see [benchmark-cases.md](benchmark-cases.md)):
for each of the 125 observations in ST5's first ICSARA (2024-06-03), could a reviewer holding
only the DIA as filed have flagged it before filing? The labels are in
[gold/st5-icsara1.csv](gold/st5-icsara1.csv). The labels are the team's judgement, not an SEA
classification, so the file is **second-hand**. Only the observation count, the chapters and
the round-2 citations are read directly from the two ICSARAs.

## Traps first

- **No text here.** The CSV holds ids, labels and locators only. The observation text, which
  names officials, lives in the private `data/seia` submodule (commit dad3397):
  `gold/st5-icsara-observations.csv` (125 round-1 and 46 round-2 texts, keyed by `obs_id`; an
  earlier version had 58, counting a template's headings as items)
  and `gold/st5-icsara2-items.csv` (the round-2 items with `parent_obs_id`).
- **Model-vs-model agreement.** Both passes were Claude Opus 5.5 with the same guide; the
  agreement below measures consistency, not agreement between independent human experts.
- **There are 125 observations, not "about 125".** Numbers 124 and 125 sit at a smaller indent
  in the PDF text; a parser keyed on indentation misses them.
- **Annexes were not read.** Labels that rest on an annex or a KMZ (obs 6, 116, 120-122) take
  the observation's description of the file at face value.
- **One case, one evaluator team.** The detectable share is a property of this file, not of
  the SEIA.

## The rule

The question is: could a careful reviewer, holding only the DIA as filed (form, chapters,
annexes), the law and regulations, and the SEA's published guides, have flagged this
without new facts and without a judgement call on significance?

| `label` | When |
|---|---|
| `pre_filing_detectable` | Two statements disagree; content a rule, guide or the DIA form requires is absent; a figure, reference, regulation version or file is wrong, stale, unreadable or missing |
| `expert_judgement` | Significance, method adequacy or permit applicability; an agency's own standard or preference; field-visit findings; new studies, monitoring or voluntary commitments (CAV); clarifications and extra detail |

| `detect_kind` | When |
|---|---|
| `internal_contradiction` | Two statements in one chapter or in the e-SEIA form disagree |
| `cross_chapter_mismatch` | A chapter disagrees with another chapter, an annex, a figure, a plan or a KMZ |
| `missing_mandatory` | Required content is absent or incomplete |
| `other` | A formal defect of another kind: a typo in a figure, a wrong or outdated regulation, a leftover from another project, an unreadable file |

`detect_kind` is decided in this order, first match wins:
1. Two statements disagree inside one chapter or the form: `internal_contradiction`.
2. A chapter disagrees with another chapter, an annex, a figure, a plan or a KMZ:
   `cross_chapter_mismatch`.
3. Content that a rule, a guide or the DIA form requires is absent or incomplete:
   `missing_mandatory`.
4. Anything else formal, including a file the DIA cites but does not attach or that cannot
   be read: `other`.

Tie-breakers: an observation with several requests takes the label of its main request
(mixed ones say `mixed` in `notes`); "present X" is detectable only when X is required for
this project type; on disagreement between annotators, a row stays detectable only if the
defect is visible in the filed text.

## How it was labelled (2026-12-05)

1. The ICSARA PDF was split into observations with `pdftotext -layout` and a numbering
   parser (125, consecutive, 11 chapters).
2. First pass: three annotators (Claude Opus 5.5), 41-42 observations each, checking every
   claim against the text of the filed DIA (e-SEIA form XML and the 10 chapter PDFs).
3. Second pass: one blind annotator labelled all 125 without seeing the first pass.
4. Agreement on `label`: **111 of 125 (89%), Cohen's kappa 0.71**, from this table:

   | | Second: detectable | Second: judgement |
   |---|---|---|
   | **First: detectable** | 25 | 13 |
   | **First: judgement** | 1 | 86 |

   The 14 disagreements (obs 7, 18, 31, 34, 36, 37, 38, 41, 42, 45, 48, 75, 78, 115) were
   adjudicated with the rule above: 13 became judgement, obs 45 stayed detectable after its
   defect was checked in the filed chapter 6. Eight of them are clarification-type requests in
   chapter 1. `annotator` marks each row `agreed` or `adjudicated`. Where both passes said
   detectable but chose different kinds (obs 9, 16, 60, 116), the ordered rule decided.
5. `round2_outcome` comes from the ICSARA complementario (2024-12-16): an item citing
   "respuesta N de la Adenda" refers to round-1 observation N. The strongest outcome wins
   (reiterated > reformulate > complement; "reformulate" occurs only in PAC threads, so no
   round-1 row has it); blank means round 2 does not cite it.

No person has reviewed the labels yet; a domain expert's pass is the next step to raise
confidence.

## Results

**26 of 125 observations (21%) were catchable before filing.**

| ICSARA chapter | Observations | Detectable |
|---|---|---|
| 1 Descripción de proyecto | 41 | 12 |
| 2 Normativa ambiental aplicable | 5 | 1 |
| 3 PAS | 1 | 0 |
| 4 Efectos del art. 11 (inexistencia) | 16 | 2 |
| 5 Plan de contingencias y emergencias | 9 | 3 |
| 6 Ficha resumen | 1 | 0 |
| 7 Planes de desarrollo comunal | 4 | 1 |
| 8 Políticas y planes regionales | 2 | 1 |
| 9 Compatibilidad territorial | 3 | 1 |
| 10 Compromisos voluntarios | 20 | 0 |
| 11 Otras consideraciones | 23 | 5 |

| `detect_kind` | Rows |
|---|---|
| `other` | 9 |
| `missing_mandatory` | 6 |
| `cross_chapter_mismatch` | 6 |
| `internal_contradiction` | 5 |

**Round 2.** 14 round-1 observations are cited again in the ICSARA complementario: 5 of
them detectable (all "complement"), 9 judgement (6 "complement", 3 "reiterated"). No
detectable observation was reiterated: once pointed out, the titular fixed formal defects,
while the reiterated ones are judgement calls (the paleontological monitoring, tree
replacement, road access).

What the detectable rows look like, in the team's words: the stage contradiction (form says
no stages, description says four), the useful life given as 25, 26.5 and 33.5 years, a
malformed surface figure, a contingency table pasted under the wrong risk, the water
company named differently in two chapters, an outdated national energy policy, the
medium-vehicle emission rule applied to light vehicles, leftovers from another project, an
annex index that skips annexes the chapters cite.

## Columns

| Column | Content |
|---|---|
| `obs_id` | `R1-C<n>-<NNN>`: `<n>` is the **ICSARA** chapter number (1-11), `<NNN>` the observation's own number |
| `dia_chapter` | The ICSARA chapter **title** in Spanish, not a number. ICSARA chapters do not match DIA chapter numbers: ICSARA chapter 2 (Normativa) is about DIA chapter 6 |
| `label`, `detect_kind` | As above; `detect_kind` is blank exactly on the judgement rows |
| `evidence_ref` | Where the defect is visible in the filed DIA: `<doc>` or `<doc>#<locator>`, joined by `;`. `doc` is `dia-form`, `dia-cap1`..`dia-cap10`, `dia-inicio` or `dia-anexo-<n>` (a whole annex, not read). A row of Tabla 6-1 is `dia-cap6#Tabla 6-1/<regulation>`. Blank is allowed on judgement rows |
| `round2_outcome` | `reiterated`, `complement` or blank |
| `parent_obs_id` | Blank in this file; used by round-2 rows in the private `st5-icsara2-items.csv` |
| `agency_attributed` | The body, only when the text says it is that body's requirement (3 rows) |
| `annotator` | `claude-opus-5-5 x2 (agreed)` or `claude-opus-5-5 (adjudicated)` |
| `confidence` | high, medium, low |
| `notes` | Own words, no quotes, no names |

The `dia-*` documents are in `data/seia` under
`docs/2161802015/evaluacion/002_Declaración_de_impacto_ambiental_DIA/` (form XML and chapter
PDFs); the ICSARA under `040_...` and the complementario under `089_...`.

## What this gives the benchmark

A pre-filing checker scores against the 26 detectable rows (recall) and the 99 judgement
rows (it should not claim them). The days-saved comparison is a separate model: the
baseline is 368 days with 253 suspended (`benchmark-cases.md`); how much of the suspension a
cleaner first filing would remove is **not established** by these labels alone.
