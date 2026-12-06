# Gold: do ST5's corrected chapters contain what the answers say?
- Sources: https://seia.sea.gob.cl/archivos/2024/11/11/ST5_Anexo_Adenda.pdf, https://seia.sea.gob.cl/archivos/2025/03/18/ST5_Anexo_Adenda_Complementaria.pdf, https://seia.sea.gob.cl/expediente/expedientesEvaluacion.php?modo=ficha&id_expediente=2161802015 (index rows 72 and 101: annexes A-05 and AC-04)
- Last verified: 2026-12-05
- Confidence: second-hand

An Adenda answer often delegates its content: "the corrected chapter N, attached in annex
A-05, includes it". [gold-st5-adenda.md](gold-st5-adenda.md) counted such pointers as
answers. This file opens the corrected chapters and checks them. The data is in
[gold/st5-pointer-check.csv](gold/st5-pointer-check.csv), one row per checked answer. The
labels are the team's, so the file is **second-hand**; the archive contents and sizes are
read from the files SEA published.

## Traps first

- **ST5's chapter 2 "final version" was filed as an empty file.** Annex AC-04 of the Adenda
  complementaria (2025-03-18) holds two chapters. Chapter 2, the plan for preventing
  contingencies and emergencies, is a **0-byte** entry: its RAR5 header declares zero packed
  and zero unpacked bytes. The archive is byte-identical to the one e-SEIA serves (950,374
  bytes, sha256 `778cc44fbc231ed90d48237173f0e7f598d6bb5a49bdb7f529d283fc07fdaf11`,
  re-fetched from e-SEIA on 2026-12-05). The archive is in the private `data/seia`; the hash
  lets anyone check a copy downloaded from e-SEIA. Round-2 item 4.1's answer points
  there for its only content, and the project was approved six weeks later. A checker only
  has to test that a cited file is non-empty.
- **"Corrected chapters" means a few chapters, not the whole DIA.** Annex A-05 (Adenda,
  2024-11-11) holds chapters 2, 4, 5, 6, 7 and 10; AC-04 holds 2 and 5. No answer points to a
  chapter that is not there.
- **Annexes are RAR5.** `bsdtar` (libarchive) lists them, but its RAR5 support is partial: an
  entry it reports as 0 bytes must be confirmed from the RAR5 header before calling it empty.
- **Some answers cite the wrong annex.** Answer 1 points to the summary sheet in A-06, which
  is the soil study; the corrected sheet is chapter 10 in A-05 (read in the private texts).

The archive contents, the 0-byte entry and every locator rest on the private `data/seia`
copies; the CSV carries only ids, locators and own-words notes.

## How it was checked (2026-12-05)

The 32 answers were found by searching the answer texts for a corrected chapter or annex
A-05/AC-04: 27 round-1 answers and 5 round-2 answers. For each one, an annotator listed the
asks the answer delegates to the chapter, looked for each in the chapter's text
(`pdftotext`), and labelled the pointer:

| Value | Rule |
|---|---|
| `present` | Every delegated ask is in the chapter, specifically |
| `partial` | Some delegated asks are there, some are not |
| `absent` | The chapter is readable but holds none of them |
| `unreadable` | The cited file is missing, empty or not text |
| `no_delegation` | The answer gives the content itself; the pointer is only a reference |

A delegated ask not found in the chapter counts as unanswered, and the answer's status is
re-derived with the rule in `gold-st5-adenda.md`.

Two passes covered all 32: a first pass, and a blind pass that did not see the first and
set the label before seeing the current status. They agreed on 31 of 32 (present versus
not: 23 both, 8 neither, 1 split; kappa 0.92). The split, observation 97, was adjudicated
`partial`. Both passes found the same gap (the requested end-of-first-year evaluation of a
voluntary monitoring commitment is missing), and the rule asks for every delegated ask.
Annotators were Claude Opus 5.5 (model-vs-model), and no person has reviewed the labels. With
32 items and one split, the kappa says little beyond "the two passes rarely disagreed".

## Results

| `pointer_check` | Answers |
|---|---|
| present | 23 |
| partial | 6 |
| unreadable | 1 |
| no_delegation | 2 |
| absent | 0 |

**6 of 32 statuses fall, none rises.** All six were `complete`:

| Answer | Now | What the chapter lacks (own words) |
|---|---|---|
| R1-C4-060 | partial | The Maipo air-quality norm is added to the compliance plan, but the article 6 analysis the observation asked to extend still lists only other basins' norms |
| R1-C7-074 | partial | The chapter places the project in its zone only; no analysis of the communal plan's objectives, roads, risk or protection rules |
| R1-C8-078 | partial | Most "no relation" rows of the plans table still carry no technical argument |
| R1-C10-097 | partial | The monitoring commitment lacks the requested end-of-first-year evaluation |
| R1-C10-101 | partial | The education commitment still caps the talks at two schools; other groups are only kept in mind |
| R2-C4-4.1 | missing | The cited chapter 2 is the empty file |

One more answer (R1-C1-029) is `partial` on the pointer but was already `partial`.

Two round-2 answers (10.9, 10.15) also cite the empty chapter 2, but they reproduce their
tables in the answer itself, so the empty file does not change them.

**Effect on [gold-st5-adenda.md](gold-st5-adenda.md):** round-1 answers are now 78 complete,
32 partial, 14 deflected and 1 missing (were 83 and 27). Follow-up rates are 10% for complete
answers and 25% for partial ones (were 11% and 26%). The Adenda complementaria closed 43 items
`complete`, 2 `partial` and 1 `missing`. **Of the five round-1 answers that fell, the SEA
reopened one** (74, as round-2 items 7.1 and 8.1); the other four came back in no round-2
item. A reopening does not show the evaluator saw the pointer gap: 7.1 and 8.1 may rest on
other grounds *(our reading: as with the deflected answers, the evaluator does not check
what a pointer promises)*.

Smaller defects seen in passing, which change no status: the A-05 contingency chapter reuses
one risk table's title for another table, and a voluntary commitment cites the recycling law
by a wrong number.

## Columns

`st5-pointer-check.csv`:
- `item_id`: as in `st5-adenda-answers.csv` or `st5-icsara2.csv`.
- `round`.
- `chapters_cited`.
- `delegated_asks`: a count (0 for `no_delegation`).
- `pointer_check`: final.
- `first_check`, `blind_check`.
- `passes`: `agreed` or `adjudicated`.
- `locator`: the chapter (`a05-CapN` for annex A-05, `ac04-CapN` for AC-04) plus a section or
  table, no text. The `.txt` names are the team's local text extractions; the section and
  table numbers are the chapter's own. Blank when `unreadable` or `no_delegation`.
- `status_before`, `status_after`.
- `confidence`.
- `notes`: own words.

`st5-adenda-answers.csv` gains `pointer_check` (blank for answers not checked) and
`status_before_pointer_check`. `st5-icsara2.csv`'s `final_status` for 4.1 is now `missing`.

The archives are in the private `data/seia` under
`docs/2161802015/evaluacion/072_Adenda/adjuntos/Anexo_A-05_Capitulos_version_corregida.rar`
and `101_Adenda_complementaria/adjuntos/Anexo_AC-04_Capitulos_version_final.rar`.
