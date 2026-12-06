# Gold: Kimal - Lo Aguirre ICSARA observations, pre-filing detectable or expert judgement
- Sources: https://seia.sea.gob.cl/expediente/expedientesEvaluacion.php?modo=ficha&id_expediente=2160211381 (index row 219: ICSARA, 2024-01-29; row 302: ICSARA complementario, 2025-02-25; row 3: the EIA and its attachment list)
- Last verified: 2026-12-06
- Confidence: second-hand

The same question as [gold-st5-icsara1.md](gold-st5-icsara1.md), asked of benchmark case 4
([benchmark-kimal-lo-aguirre.md](benchmark-kimal-lo-aguirre.md)), an EIA instead of a DIA:
could a careful reviewer, holding only the filed EIA, the law and regulations and the SEA's
published guides, have flagged the observation before filing? The labels are in
[gold/kimal-icsara1.csv](gold/kimal-icsara1.csv), one row per sampled observation. They are
the team's work, so the file is **second-hand**; counts and numbering are read from the
ICSARA itself.

## Traps first

- **Kimal is 14 times ST5.** The round-1 ICSARA runs 753 pages with observations numbered
  1 to 1,698: **1,697 observations**, because number 30 is an empty entry. ST5's had 125. The
  ICSARA complementario runs 711 pages with 1,391 items, and the Adenda answered in at least
  nine volumes.
- **Numbering parsers miss items.** Observation 990 has no space after its dot. A parser that
  insists on one stops there and reports 989. Observation 1,698 carries the full summary-sheet
  template (about 39,000 characters), so a size filter can drop it.
- **Chapters are contiguous number ranges**, under roman-numeral headings (I to XVII). The
  ICSARA complementario uses arabic headings instead (1 to 16).
- **Most evidence is in annexes that are not available.** The EIA has 139 attachments, about
  7.4 GB. The private `data/seia` holds the 13 chapter PDFs that e-SEIA serves as PDFs. It
  lacks chapters 2, 7, 9, 13, 14 and 15 (served only as zips) and every annex, including the
  line base and the permit (PAS) annexes. Of the 45 detectable rows, 13 cite an available chapter
  (some show only one side of the defect there). The other 32 rest on the observation's own description of an annex,
  and carry `not-available:<annex>` and at most `medium` confidence.

## How it was labelled (2026-12-05)

1. The ICSARA was split into observations with `pdftotext -layout` and a numbering parser.
   The count was checked item by item: 1 to 1,698 consecutive, with one empty number (30).
2. **Sample, not census** (decided by the team on 2026-12-05, given the size). 20% of each
   chapter was drawn, rounded up and at least 1, for a total of **346**. The draw used Python's
   `random.Random(57)`. Chapters were taken in order I to XVII, and each draw was
   `rng.sample(pool, k)` from that chapter's observations, sorted by number, without 30.
3. **Rule:** the ST5 round-1 rule and tie-breakers, adapted to an EIA. They add two
   tie-breakers. In a PAS, a content the regulation lists as required and that is plainly
   absent is `missing_mandatory`, while its adequacy is judgement. In the line base, requests
   for more campaigns, points or seasons are judgement, unless a named guide's minimum is
   plainly unmet.
4. **Two passes.** The first pass was three annotators on consecutive thirds of the sample.
   The blind pass was three annotators on interleaved thirds, so no batch pairs the same two
   annotators. Neither pass saw the other.
5. **Agreement** on the label: **329 of 346 (95.1%), Cohen's kappa 0.81** (ST5: 89%, 0.71).

   | | Blind: detectable | Blind: judgement |
   |---|---|---|
   | **First: detectable** | 43 | 8 |
   | **First: judgement** | 9 | 286 |

   The table recomputes from `first_label` and `blind_label`. **Adjudication** followed
   ST5's rule: a disputed row stays detectable only if the defect is visible in the filed
   text, and mixed rows are judgement.
   - **Kept detectable (2):** 1556 is visible in chapter 8. 769 matches 904 and 1106, which
     both passes labelled detectable under the same section of the CONAF guide.
   - **Made judgement (15):** each `notes` cell gives the reason. For two of them, the
     chapter shows the "defect" is not one. In 38, the permanent roads lead to the towers
     and the station needs no new road. In 113, the 7 and 8 m³ mixer trucks serve different
     works.
   - **Kind:** the passes agreed on 35 of the 43 rows both called detectable. The other 8
     were set by the guide's first-match order.

All annotators were Claude Opus 5.5, so this is model-vs-model agreement. No person has
reviewed the labels.

## Results

**45 of the 346 sampled observations are detectable. Weighted by chapter, 13.1% ± 3.1
(95%, stratified estimate with finite-population correction), about 220 of 1,697.** ST5:
21% (26 of 125).

| ICSARA chapter | Observations | Sampled | Detectable |
|---|---|---|---|
| I Descripción del proyecto | 181 | 37 | 5 |
| II Área de influencia | 30 | 6 | 1 |
| III Línea de base | 288 | 58 | 6 |
| IV Normativa ambiental aplicable | 26 | 6 | 1 |
| V Permisos ambientales sectoriales | 654 | 131 | 10 |
| VI Predicción y evaluación de impactos | 178 | 36 | 9 |
| VII Efectos del artículo 11 | 105 | 21 | 3 |
| VIII Medidas de mitigación, reparación y compensación | 74 | 15 | 6 |
| IX Contingencias y emergencias | 35 | 7 | 2 |
| X Plan de seguimiento | 12 | 3 | 0 |
| XI Políticas y planes evaluados estratégicamente | 3 | 1 | 0 |
| XII Planes de desarrollo comunal | 31 | 7 | 2 |
| XIII Planes regionales | 5 | 1 | 0 |
| XIV Compatibilidad territorial | 4 | 1 | 0 |
| XV Compromisos ambientales voluntarios | 58 | 12 | 0 |
| XVI Otras consideraciones | 12 | 3 | 0 |
| XVII Ficha resumen | 1 | 1 | 0 |

**The difference from ST5 is mostly the instrument, not the review.** An EIA carries two
large blocks a DIA lacks or keeps small:
- **PAS observations (chapter V, 39% of the ICSARA)** are 7.6% ± 4.1 detectable. They are
  mostly CONAF field findings and disputes over the forestry sampling.
- **Line-base observations (III)** are 10% in the sample.

Without those two chapters, Kimal is **18.8% ± 5.5**, which is statistically the same as
ST5's 21%. The chapters both cases share agree in direction: voluntary commitments 0 of 12
(ST5: 0 of 20) and contingencies 2 of 7 (ST5: 3 of 9).

| `detect_kind` | Kimal (sample) | ST5 |
|---|---|---|
| `other` | 21 | 9 |
| `cross_chapter_mismatch` | 11 | 6 |
| `missing_mandatory` | 10 | 6 |
| `internal_contradiction` | 3 | 5 |

`other` dominates because of two families. In the PAS 150 expert reports, in-text citations
do not match the reference lists. And three impact ratings misapply a published SEA
criterion, for example noise above the physiological threshold for fauna rated "not
significant". Those three sit closest to the judgement line *(our reading)*.

What the detectable rows that cite an available chapter look like, in our words:
- **Chapter 1:** the permanent and temporary surfaces do not add up to the table's total;
  blasting, a 500 kVA generator and helicopter trips are declared but absent from the
  emission summaries.
- **Chapter 10:** a lighting standard is cited without its number.
- **Chapter 12:** an expired communal plan is analysed; a regional plan listed as in force
  is never analysed.
- **Chapter 8:** the plan omits the environmental regulator's reporting resolutions, and
  one plan reports outside the regulator's platform.

## Columns

`kimal-icsara1.csv`:
- `obs_id`: `K1-<roman chapter>-<NNNN>`, with the ICSARA's own number.
- `chapter`.
- `label`, `detect_kind`: final; `detect_kind` is blank exactly on judgement rows.
- `evidence_ref`: `eia-cap<N>#<section or table>`, or `not-available:<annex>`. No text.
- `first_label`, `first_kind`, `blind_label`, `blind_kind`: the two passes before
  adjudication.
- `passes`: `agreed` or `adjudicated`.
- `confidence`: the lower of the two passes' confidences; `medium` when adjudicated.
- `notes`: own words, no names.

Round 2, agency attribution and answer status are out of scope here. The ICSARAs and
chapters are in the private `data/seia` under `docs/2160211381/evaluacion/219_*`, `302_*`
and `003_Estudio_de_impacto_ambiental/`.
