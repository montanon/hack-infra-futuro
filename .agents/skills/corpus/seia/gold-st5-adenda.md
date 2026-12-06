# Gold threads: ST5's Adenda answers, round-2 items, and where the suspended days went
- Sources: https://seia.sea.gob.cl/archivos/2024/11/11/ST5_Anexo_Adenda.pdf, https://seia.sea.gob.cl/archivos/2024/11/11/ST5_Anexo_Informe_Anexo_PAC.pdf, https://seia.sea.gob.cl/archivos/2025/03/18/ST5_Anexo_Adenda_Complementaria.pdf, https://firma.sea.gob.cl/publicaciones/2024/12/17/1734398125_2163899797, https://seia.sea.gob.cl/expediente/newPlazos.php?modo=ficha&id_expediente=2161802015
- Last verified: 2026-12-05
- Confidence: second-hand

This file follows each of ST5's round-1 observations through the titular's answer (the
Adenda, 2024-11-11) into the ICSARA complementario (2024-12-16) and the Adenda
complementaria (2025-03-18). It continues [gold-st5-icsara1.md](gold-st5-icsara1.md) (were
the observations catchable before filing?) and [gold-st5-attribution.md](gold-st5-attribution.md)
(who asked?). The data is in [gold/st5-adenda-answers.csv](gold/st5-adenda-answers.csv), one
row per round-1 answer, and [gold/st5-icsara2.csv](gold/st5-icsara2.csv), one row per round-2
item. The labels are the team's, so the file is **second-hand**. The dates and counts of
items are read from the documents.

## Traps first

- **Round 2 has 46 items, not 58.** Item 5.1 embeds the summary-sheet template, and its
  headings (5.2-5.13) look like items to a numbering parser.
Statements in this file about the documents' wording (how an item cites round 1, which
answer copies which, where an answer sits) were checked against the texts in the private
`data/seia`; the CSVs carry only ids and own-words notes.

- **"Respuesta N de la Adenda" is how round 2 cites round 1**, but not always. Items 3.3, 3.5
  and 9.3 follow up round-1 observations 55, 62 and 88 without that phrase: 21 items follow
  up round 1, not 18.
- **Answers to citizens live in a separate annex** (`Informe Anexo PAC`), numbered by
  citizen observation, not by ICSARA observation. All 20 items of round-2 chapter 10 thread
  into it.
- **The Adenda answers every observation by number**, so an answer exists for all 125. One
  answer (32) is a copy of the answer before it: the number is there, but the content is not.
- **Pointers to corrected chapters were checked; other annexes were not.** 27 round-1 answers
  and 5 round-2 answers that cite a corrected chapter (A-05, AC-04) were checked against it,
  and 6 statuses fell (see [gold-st5-pointer-check.md](gold-st5-pointer-check.md)). Answers
  that point only to plans, studies or documents (A-01 to A-04, A-06) were not checked; how
  many there are was counted in the private texts, not in a public column.

## The labels

**Round-1 answers, `answer_status`.** The status describes the answer, not what the SEA did
next:

| Value | Rule |
|---|---|
| `complete` | Every distinct ask gets a substantive answer, or a pointer to a named corrected document that contains it (checked for corrected chapters, see `gold-st5-pointer-check.md`; taken on trust for other annexes) |
| `partial` | At least one ask is answered and at least one is not. Also: a smaller or substitute measure than requested; a commitment made conditional on a later permit; a document that fails a stated requirement (e.g. a certificate older than the 12 months asked) |
| `deflected` | The answer argues the request does not apply, declines it, points only to documents already in the DIA, or acknowledges a request for content without giving any |
| `missing` | No answer content for the observation |

**Round-2 items, `label`.** The question changes for round 2: could a reviewer holding the
round-1 ICSARA, the Adenda as filed and the DIA have flagged this **before the Adenda was
filed**? `detect_kind` adds `unanswered_request` (a round-1 ask or a citizen's question, or a
named part of one, has no answer) ahead of the round-1 kinds, first match wins. A PAC answer
that only points elsewhere breaks the SEA's rule that answers to citizens must be
self-contained, which round 2 states itself (item 10.7). `final_status` applies the
`answer_status` rule to the Adenda complementaria's answer.

## How it was labelled (2026-12-05)

The Adenda was split by restated observation number (125 of 125 found), and the Adenda
complementaria by item number.

| Labels | First pass | Blind second pass | Agreement |
|---|---|---|---|
| `answer_status` (4 values) | two annotators, 63 and 62 (`first_batch`) | one annotator, all 125 | 113 of 125 (90%), kappa 0.79 |
| round-2 `label` | one annotator | one annotator | 43 of 46 (93%), kappa 0.87 |

The tables compare the first pass (`first_status`, `first_label`) with the blind pass
(`blind_status`, `blind_label`), before adjudication, so their row sums (84/25/15/1) differ
from the final counts.

| | Blind: complete | Blind: partial | Blind: deflected | Blind: missing |
|---|---|---|---|---|
| **First: complete** | 83 | 1 | 0 | 0 |
| **First: partial** | 8 | 17 | 0 | 0 |
| **First: deflected** | 2 | 1 | 12 | 0 |
| **First: missing** | 0 | 0 | 0 | 1 |

| | Blind: detectable | Blind: judgement |
|---|---|---|
| **First: detectable** | 25 | 0 |
| **First: judgement** | 3 | 18 |

**Adjudication rule.** For `answer_status`, each disputed ask was looked up in the answer
text: an ask the text does not mention, or meets only with a smaller, conditional or stale
substitute, is unanswered, and the status follows from the table above. The extra clauses in
the `partial` and `deflected` rows were written at this step, for the cases the first wording
did not settle. Eleven of the 12 went to the stricter status (the exception, obs 94, offers
a smaller measure, so `partial` rather than `deflected`): most were the first pass finding a
dropped ask the blind pass missed (obs 49 commits to daily monitoring only once a permit is
obtained, while weekly monitoring was asked). For round-2 `label`, the definition decides: a
PAC answer that only points elsewhere is detectable (10.19); a request for more depth or a
different format on an ask the Adenda did answer is judgement (3.2, 10.3). `final_status` had
one pass only. All
annotators were Claude Opus 5.5 (model-vs-model), and no person has reviewed the labels.

## Results

**Round-1 answers:** 78 complete, 32 partial, 14 deflected, 1 missing. This is after the
pointer check, which moved 5 answers from complete to partial; before it, 83 and 27.

| Answer status | Answers | Followed up in round 2 |
|---|---|---|
| complete | 78 | 8 (10%) |
| partial | 32 | 8 (25%) |
| deflected | 14 | 0 |
| missing | 1 | 0 |

The 21 round-2 follow-ups point to 16 distinct round-1 observations. Partial answers were
reopened more than twice as often as complete ones. **No round-2 item has a deflected or
missing answer as its parent**: 15 observations whose ask went unmet did not come back by
number. They may have been absorbed into another item or accepted on substance; we read it as
the evaluator not catching them, including answer 32, which repeats answer 31 *(our reading: a
mechanical check catches what a reader under time pressure misses)*.

**Round-2 items: 26 of 46 (57%) were catchable in the Adenda before it was filed.**

| Thread | Items | Detectable |
|---|---|---|
| Follows up a round-1 observation | 21 | 13 |
| Citizen (PAC) thread | 20 | 11 |
| New request | 5 | 2 |

By kind: 17 `unanswered_request`, 6 `other`, 3 `cross_chapter_mismatch`. The two passes chose
the same kind for 25 of the 26. The two detectable new items point at defects the Adenda
introduced, not the DIA: stale certificates, and a contingency table changed in the corrected
chapter. No new item was a DIA defect missed in round 1. The Adenda complementaria closed 43
of 46 items `complete`, 2 `partial` and 1 `missing`: item 4.1's answer points to a chapter
filed as an empty file (see the pointer check). The project was approved (RCA, 2025-04-30).

## Where the suspended days went (estimate)

ST5 was suspended 253 days while the titular answered (`benchmark-cases.md`): **161 days**
from the ICSARA (2024-06-03) to the Adenda (2024-11-11), and **92 days** from the ICSARA
complementario (2024-12-16) to the Adenda complementaria (2025-03-18). These spans are
computed from the index dates and match the Plazos view's total.

How many days a check would have saved is **not established**. The two rounds need different
checks: round-1 items are caught by checking the DIA before it is filed, round-2 items by
checking the Adenda before it is filed. Both rows assume removing round-1 items does not
change which round-2 items exist, although some round-2 items follow up round-1 answers. It
depends on a further assumption, so we give the range:

| Assumption | Round 1 (161 d), DIA check | Round 2 (92 d), Adenda check | Saved of 253 |
|---|---|---|---|
| **Rounds are the unit**: days fall only if a round disappears. Round 2 would still have 20 judgement items | 0 | 0 | **0 days** |
| **Effort is proportional**: suspended time scales with the number of items to answer | 26 of 125 detectable: 33.5 d | 26 of 46 detectable: 52.0 d | **about 86 days (34%)** |

Neither assumption is validated. The titular's answering time is not proportional to item
count: one observation (the fossil monitoring) ran through both rounds. And some suspension
is the titular's own pace, since it asked four times to extend it. The real figure lies
between the two rows *(our inference)*. What the labels do establish:

- Without the 26 detectable round-2 items, round 2 would have had 20 items, all judgement
  calls on substance.
- 26 of 125 round-1 observations, and 26 of 46 round-2 items, are the kind a checker can
  raise before filing.

## Columns

`st5-adenda-answers.csv`: `obs_id` (as in `st5-icsara1.csv`), `answer_ref`
(`adenda1#p<page>` of the Adenda answer PDF), `answer_status` (final, after the pointer check), `pointer_check` (blank when not checked), `status_before_pointer_check`, `first_status`, `blind_status`,
`first_batch` (`1-63` or `64-125`: which first-pass annotator), `passes` (`agreed`/`adjudicated`), `confidence`, `asks` and `asks_answered` (as counted by the first
pass), `notes` (own words).

`st5-icsara2.csv`: `obs_id` (`R2-C<n>-<N.M>`), `parent_obs_id`, `thread` (`linked`, `pac`,
`new`), `label` and `detect_kind` (final), `first_label`, `blind_label`, `blind_kind`, `evidence_ref` (`adenda1#p<n>`,
`adenda1-pac#<respuesta n>` or `dia-*` locators, no text), `round2_outcome` (what the item asks, from its own wording: `reiterated`,
`complement` or `reformulate`; blank for the 5 new items), `final_status`,
`passes`, `confidence`, `notes`.

The Adenda PDFs are in `data/seia` under `docs/2161802015/evaluacion/072_Adenda/adjuntos/`
and `101_Adenda_complementaria/adjuntos/`.
