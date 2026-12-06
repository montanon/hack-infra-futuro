# Gold: Kimal - Lo Aguirre ICSARA observations, pre-filing detectable or expert judgement
- Sources: https://seia.sea.gob.cl/expediente/expedientesEvaluacion.php?modo=ficha&id_expediente=2160211381 (index row 219: ICSARA, 2024-01-29; row 302: ICSARA complementario, 2025-02-25; row 3: the EIA and its attachment list, including the three "Carta Archivos de Gran Tamaño" requests)
- Last verified: 2026-12-05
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
- **e-SEIA does not publish everything the evaluators read.** The EIA's own indexes list
  annexes that are not among its 139 published attachments. The ICSARA nevertheless comments
  on them in detail:
  - **Apéndice 11-8C, the PAS 150 forestry expert reports.** The PAS 150 annex lists it and
    cites it five times, but its zip holds only appendices A, B and D. A signed request from
    the titular for delivery of large files, dated 2023-10-20 and carrying a receiving office's
    stamp of the same day (oficina de partes), names it, so it very likely went on physical media
    *(our inference: a request is not proof of delivery)*. The requests are attachments of the
    EIA (row 3).
  - **Anexo 7-1, the biodiversity offset plan.** Chapter 7 and the EIA's general index list
    it, but the chapter 7 zip holds only annexes 7-2 to 7-5. No large-file request names it,
    though one names two chapter 7 appendices on the compensation sites (0.2 and 2.2 GB) *(our
    reading: 7-1 probably went with them)*.

  Three such requests, from 2023-10-19 and 20, list 33 files in all, from 103 MB to 334 GB,
  mostly line-base cartography and models. A reviewer working from e-SEIA alone cannot see
  them.
- **Most evidence is in annexes.** The EIA's 139 attachments total about 7.4 GB. The private
  `data/seia` holds the chapters served as PDFs, plus three files fetched for the annex check
  below (Anexo 1-07, Anexo 11-08 and the chapter 7 zip). Rows that rest only on the
  observation's description of an annex carry `not-available:<annex>`, at most `medium`
  confidence.

## How it was labelled (2026-12-05)

1. The ICSARA was split into observations with `pdftotext -layout` and a numbering parser.
   The count was checked item by item: 1 to 1,698 consecutive, with one empty number (30).
2. **Sample, not census** (decided by the team on 2026-12-05, given the size). 20% of each
   chapter was drawn, rounded up and at least 1, for a total of **346**. The draw used Python's
   `random.Random(57)`. Chapters were taken in order I to XVII, and each draw was
   `rng.sample(pool, k)` from that chapter's observations, sorted by number, without 30. The
   chapters' number ranges are in the results table, so the draw can be repeated without the
   private texts.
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
   - **Kept detectable (2):** 1556 is visible in EIA chapter 8. 769 matches 904 and 1106, which
     both passes labelled detectable under the same section of the CONAF guide.
   - **Made judgement (15):** each `notes` cell gives the reason. For two of them, the
     chapter shows the "defect" is not one. In 38, the permanent roads lead to the towers
     and the station needs no new road. In 113, the 7 and 8 m³ mixer trucks serve different
     works.
   - **Kind:** the passes agreed on 35 of the 43 rows both called detectable. The other 8
     take the first match in the guide's order (contradiction, then mismatch, then missing
     content, then other): 1175, 1358 and 1497 become `internal_contradiction`, 133 and 134
     `cross_chapter_mismatch`, and 1304, 1316 and 1324 `missing_mandatory`. The annex check
     below later moved 133 to judgement, so 7 of these 8 remain detectable.

All annotators were Claude Opus 5.5, so this is model-vs-model agreement. No person has
reviewed the labels.

## Results

**44 of the 346 sampled observations are detectable. Weighted by chapter, 12.8% ± 3.1
(95%, stratified estimate with finite-population correction), about 217 of 1,697.** These
figures are after the annex check below, which moved one row to judgement; before it, they
were 45 and 13.1%. ST5: 21% (26 of 125).

| ICSARA chapter | Numbers | Observations | Sampled | Detectable |
|---|---|---|---|---|
| I Descripción del proyecto | 1-182 | 181 | 37 | 4 |
| II Área de influencia | 183-212 | 30 | 6 | 1 |
| III Línea de base | 213-500 | 288 | 58 | 6 |
| IV Normativa ambiental aplicable | 501-526 | 26 | 6 | 1 |
| V Permisos ambientales sectoriales | 527-1180 | 654 | 131 | 10 |
| VI Predicción y evaluación de impactos | 1181-1358 | 178 | 36 | 9 |
| VII Efectos del artículo 11 | 1359-1463 | 105 | 21 | 3 |
| VIII Medidas de mitigación, reparación y compensación | 1464-1537 | 74 | 15 | 6 |
| IX Contingencias y emergencias | 1538-1572 | 35 | 7 | 2 |
| X Plan de seguimiento | 1573-1584 | 12 | 3 | 0 |
| XI Políticas y planes evaluados estratégicamente | 1585-1587 | 3 | 1 | 0 |
| XII Planes de desarrollo comunal | 1588-1618 | 31 | 7 | 2 |
| XIII Planes regionales | 1619-1623 | 5 | 1 | 0 |
| XIV Compatibilidad territorial | 1624-1627 | 4 | 1 | 0 |
| XV Compromisos ambientales voluntarios | 1628-1685 | 58 | 12 | 0 |
| XVI Otras consideraciones | 1686-1697 | 12 | 3 | 0 |
| XVII Ficha resumen | 1698 | 1 | 1 | 0 |

**The difference from ST5 is mostly the instrument, not the review.** An EIA carries two
large blocks a DIA lacks or keeps small:
- **PAS observations (chapter V, 39% of the ICSARA)** are 7.6% ± 4.1 detectable. They are
  mostly CONAF field findings and disputes over the forestry sampling.
- **Line-base observations (III)** are 10% in the sample.

Without those two chapters, Kimal is **18.1% ± 5.4**, which is statistically the same as
ST5's 21%. The chapters both cases share agree in direction: voluntary commitments 0 of 12
(ST5: 0 of 20) and contingencies 2 of 7 (ST5: 3 of 9).

| `detect_kind` | Kimal (sample) | ST5 |
|---|---|---|
| `other` | 18 | 9 |
| `missing_mandatory` | 13 | 6 |
| `cross_chapter_mismatch` | 8 | 6 |
| `internal_contradiction` | 5 | 5 |

`other` is largest mostly because of one family: in the PAS 150 expert reports, in-text
citations do not match the reference lists. Three `missing_mandatory` rows (1304, 1316,
1324) are impact ratings that ignore a published SEA criterion, for example noise above
the physiological threshold for fauna rated "not significant". They sit closest to the
judgement line *(our reading)*.

What the detectable rows that cite an available chapter look like, in our words:
- **Chapter 1:** the permanent and temporary surfaces do not add up to the table's total;
  helicopter trips and Lo Aguirre's 500 kVA assembly generator are declared but absent from
  the emissions estimate (confirmed in Anexo 1-07).
- **Chapter 10:** a lighting standard is cited without its number.
- **Chapter 12:** an expired communal plan is analysed; a regional plan listed as in force
  is never analysed.
- **EIA chapter 8 (ICSARA chapter IX):** the plan omits the environmental regulator's reporting resolutions, and
  one plan reports outside the regulator's platform.

## Annex check (2026-12-05)

Three annexes were fetched for the 16 rows that were detectable before the check and cite
them: Anexo 1-07 (emissions
estimate, six files), Anexo 11-08 (PAS 150) and the chapter 7 zip.

| `annex_check` | Rows | What was found |
|---|---|---|
| `confirmed` | 3 | 134: no helicopter emissions in any of the six files. 132: the Kimal station's 500 kVA assembly generator is in the Antofagasta inventory, Lo Aguirre's is in none. 1498: five of the 19 species in Anexo 7-2's threatened-species table never appear in chapter 7, and one of them is listed as least concern |
| `not_found` | 1 | 133: the inventories already estimate blasting at tower foundations and roads (150 blasts each in Atacama and Coquimbo). The observation asked for something the annex had, so the row is now judgement |
| `not_published` | 12 | 8 cite the PAS 150 expert reports (Apéndice 11-8C): 7 name the expert report or its per-basin threat section, and 769 is read as one because it repeats 904's and 1106's request *(our inference)*. 4 cite Anexo 7-1. See the trap above |

Of these 16 rows, 3 were confirmed, 1 was refuted and 12 cannot be reached from e-SEIA's
copy. Their `notes` say "per the observation", since only the ICSARA describes them.

**A lower bound.** If the 12 unreachable rows are counted as not detectable, Kimal is 9.2% ±
2.7, and 15.5% ± 5.1 without chapters III and V. The headline 12.8% includes them, on the
observation's word.

## Columns

`kimal-icsara1.csv`:
- `obs_id`: `K1-<roman chapter>-<NNNN>`, with the ICSARA's own number.
- `chapter`.
- `label`, `detect_kind`: final; `detect_kind` is blank exactly on judgement rows.
- `evidence_ref`: `eia-cap<N>#<section or table>`, `annex-<N>#<locator>` for a checked annex
  (`N` as in `1-7`, `7-2`), or `not-available:<annex>` for any annex not read, checked or
  not. No text.
- `annex_check`: `confirmed`, `not_found` or `not_published` for the 16 rows checked against
  an annex; blank otherwise. A `not_found` row keeps its two passes' labels and gets a final
  `expert_judgement`.
- `first_label`, `first_kind`, `blind_label`, `blind_kind`: the two passes before
  adjudication.
- `first_confidence`, `blind_confidence`: each pass's own confidence.
- `passes`: `agreed` or `adjudicated`.
- `confidence`: the lower of the two; `medium` when adjudicated.
- `notes`: own words, no names.

Round 2, agency attribution and answer status are out of scope here. The ICSARAs and
chapters are in the private `data/seia` under `docs/2160211381/evaluacion/219_*`, `302_*`
and `003_Estudio_de_impacto_ambiental/`.
