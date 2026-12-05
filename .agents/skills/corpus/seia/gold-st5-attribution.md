# Gold attribution: which agency raised each ST5 round-1 ICSARA observation
- Sources: https://seia.sea.gob.cl/expediente/expedientesEvaluacion.php?modo=ficha&id_expediente=2161802015, https://seia.sea.gob.cl/archivos/2024/06/03/a3c_1717472866_DFE4ECFC-ED94-4467-BB66-5E396EEE24D2.pdf
- Last verified: 2026-12-05
- Confidence: second-hand

The ICSARA speaks in the SEA's voice: only 3 of its 125 observations name the body asking.
This file traces each observation back to the agencies' pronouncement letters (oficios) in
ST5's document index. The result is in [gold/st5-attribution.csv](gold/st5-attribution.csv),
the letter-side evidence in [gold/st5-attribution-items.csv](gold/st5-attribution-items.csv)
(one row per letter request) and the per-letter counts and dates in
[gold/st5-attribution-letters.csv](gold/st5-attribution-letters.csv). All three hold ids,
codes, counts and own-words topics only,
keyed by the `obs_id` of [gold/st5-icsara1.csv](gold/st5-icsara1.csv) (see
[gold-st5-icsara1.md](gold-st5-icsara1.md)). The matching is the team's work, not an SEA
record, so the file is **second-hand**. The index rows, senders and dates are read from
e-SEIA.

## Traps first

- **Index dates are upload dates, not letter dates.** Some letters are signed days or months
  before they appear in the index. For example, a SEREMI de Vivienda letter is signed in July
  2024 and indexed in November 2024. The table below gives both.
- **A letter dated after the ICSARA can still be its source.** Four observations (46, 48,
  49, 102) reproduce the Consejo de Monumentos Nacionales letter nearly word for word, and one
  keeps a paragraph naming that body as the requester. Yet the letter is signed 2024-06-07,
  four days after the ICSARA. The text reached the SEA before the signed letter, through a
  channel the index does not show *(our inference)*.
- **`sea` means "no letter carries it".** It does not prove the evaluator wrote it alone: a
  meeting, the field visit or an unindexed message can be the source.
- **The letters name officials and carry their e-mails.** They stay in the private
  `data/seia`; this file and the CSV hold only manifest row numbers and item labels.

## How it was matched (2026-12-05)

1. The 16 round-1 pronouncements were extracted as text: PDFs with `pdftotext`, the Pudahuel
   letter (a scan) by OCR (`tesseract -l spa`), and page documents from their signed
   infofirma XML. The extracted text stays private.
2. **Letter-side pass:** each letter was split into its requests, using its own numbering or
   `i1, i2...` in order. Each request was mapped to the observations that carry it (`exact`,
   `partial`) or marked `none`, i.e. not carried.
3. **Blind observation-side pass:** a separate annotator, who did not see step 2, took each
   observation and searched all letters for its source.
4. **Agreement** on "does any agency carry this observation": **120 of 125, Cohen's kappa
   0.88**. The exact set of bodies agreed on 112 of 125.

   | | Blind: agency | Blind: none |
   |---|---|---|
   | **Letter side: agency** | 97 | 4 |
   | **Letter side: none** | 1 | 23 |

   The table is recomputable from `st5-attribution.csv` (`blind_sources`, where any code
   other than `sea` means an agency) and `st5-attribution-items.csv` (every letter except rows
   45 and 76, so the CMN letter, row 44, counts; `match` not `none`). The 13 disagreements were adjudicated. A body counts when both passes link it, or when one
   links it with an exact match or at least medium confidence. Five low-confidence secondary
   links were dropped (obs 13, 17, 57, 92, 106). The four CMN rows were kept as CMN, at medium
   confidence: the blind pass had excluded that letter by its date.

All annotators were Claude Opus 5.5, so this is model-vs-model agreement. No person has
checked it.

## Results

**102 of 125 observations (82%) trace to at least one agency; 23 to no letter (`sea`); 13
combine several agencies.**

| Source | Observations |
|---|---|
| Municipalidad de Pudahuel | 36 |
| `sea` (no letter) | 23 |
| DGA | 19 |
| Gobierno Regional | 17 |
| SEREMI Medio Ambiente | 13 |
| SEREMI de Salud | 10 |
| SEREMI MOP | 7 |
| SEREMI de Transportes | 7 |
| CMN | 4 |
| SISS | 2 |
| DGAC, SAG, CONAF, SEREMI de Energía, Sernageomin | 1 each |

The most-merged observation is 82, the sanitation feasibility certificate: six bodies (DGA,
Gobierno Regional, Pudahuel, SEREMI de Salud, SEREMI Medio Ambiente, SISS) asked for it, and the ICSARA asks once.

**Per letter** (from `st5-attribution-letters.csv`). `Mapped` counts the letter's items that
the letter-side pass matched to at least one observation (`exact` or `partial`), before
adjudication; a sub-item such as `4a` is an item. The other items include statements that are
not requests, such as "no permit applies" or a closing remark. For letters after the ICSARA,
a mapping is an overlap, not a source. Letter dates were read from each letter's own text.

| Row | Body | Index date | Letter date | Mapped / items |
|---|---|---|---|---|
| 10 | SISS | 2024-04-26 | same | 3 / 3 |
| 18 | SEREMI de Energía | 2024-05-08 | same | 1 / 1 |
| 21 | SAG | 2024-05-09 | 2024-05-08 | 1 / 1 |
| 22 | DGA | 2024-05-09 | not in the text | 27 / 34 |
| 25 | SEREMI Medio Ambiente | 2024-05-13 | same | 28 / 29 |
| 26 | CONAF | 2024-05-13 | same | 1 / 1 |
| 28 | DGAC | 2024-05-14 | 2024-05-10 | 2 / 5 |
| 30 | SEREMI de Salud | 2024-05-14 | same | 18 / 23 |
| 32 | SEREMI MOP | 2024-05-16 | same | 7 / 9 |
| 33 | SEREMI de Transportes | 2024-05-16 | 2024-05-14 | 16 / 16 |
| 34 | Gobierno Regional | 2024-05-20 | 2024-05-14 | 18 / 28 |
| 35 | Municipalidad de Pudahuel | 2024-05-22 | 2024-05-20 | 54 / 75 |
| 36 | Sernageomin | 2024-05-28 | 2024-05-23 | 1 / 1 |
| 44 | CMN | 2024-06-07 | same, after the ICSARA | 12 / 14 (see traps) |
| 45 | Gobierno Regional (resend) | 2024-06-13 | 2024-06-07 | 0 / 27, a corrected copy of row 34 |
| 76 | SEREMI de Vivienda | 2024-11-22 | 2024-07-18 | 3 / 3 overlaps, after the ICSARA, not sources |

**What the SEA filtered out** (requests in letters that no observation carries), in our
words: building permits and the industrial classification (OGUC, PAS 161), the mobility
filing (IMIV), the communal development plan, baselines for lichens, fungi and insects, a
breeding-season fauna campaign, an emissions-compensation programme, the Pudahuel
municipality's verdict that the project needs a full EIA, and road restoration after
construction. Most of these are outside the DIA's environmental scope or belong to other
permits *(our reading)*.

**Against the pre-filing labels** of `gold-st5-icsara1.md`:

| Source | Observations | Pre-filing detectable |
|---|---|---|
| `sea` only | 23 | 10 (43%) |
| One or more agencies | 102 | 16 (16%) |

The evaluator's own observations are far more often formal defects. The agencies mostly ask
for substance in their own field, and of the 20 observations in the ICSARA's "Compromisos Voluntarios"
chapter (`R1-C10-*`), 14 come from the Gobierno Regional or Pudahuel (Gobierno Regional in 9,
Pudahuel in 7, 2 shared).

## Columns

| Column | Content |
|---|---|
| `obs_id` | As in `st5-icsara1.csv` |
| `sources` | `;`-separated body codes: `siss`, `energia`, `sag`, `dga`, `seremi_ma`, `conaf`, `dgac`, `salud`, `mop`, `transportes`, `gore`, `pudahuel`, `sernageomin`, `cmn`; or `sea` |
| `attribution_evidence` | `row<NNN>#<item>`: the ST5 manifest row of the letter and the letter's own item label (`i<n>` when unnumbered; prefixes such as `A4` or `R2` are the annotator's labels by section) |
| `blind_sources` | What the blind observation-side pass found, before adjudication (`sea` alone or mixed with bodies) |
| `passes` | `agreed` or `adjudicated` |
| `attribution_confidence` | high, medium, low |
| `notes` | Own words, no quotes, no names |

`st5-attribution-items.csv`: `letter_row`, `body`, `item`, `topic` (3-8 words, own words),
`icsara_obs_ids`, `match` (`exact`, `partial`, `none`), `confidence`. A link present here but
absent from `sources` is one of the five dropped at adjudication (obs 13, 17, 57, 92, 106;
17's dropped link came from the blind pass and shows in `blind_sources`).

`st5-attribution-letters.csv`: `letter_row`, `body`, `index_date`, `letter_date`,
`after_icsara`, `items`, `mapped`, `not_mapped`.

The letters are in `data/seia` under `docs/2161802015/evaluacion/<NNN>_Oficio_pronunciamiento*`,
where `<NNN>` is the manifest row.
