# Hand-off: SEIA benchmark documents (2026-12-05 21:30)

## State

- The three benchmark expedientes (Cerrillos Data Center, Datacenter ST5, Data Center
  EDCSCL11; see `.agents/skills/corpus/seia/benchmark-cases.md`) are downloaded into the
  private submodule `data/seia` (ADR-0014), at commit 0fab852 of its `main`.
- 267 of 278 document rows are in, including 192 of the 193 ground-truth (tier 1) rows.
  Every signed e-SEIA document is there as HTML plus signed XML; also the direct files, the
  adenda attachments, ST5's DIA chapters and form XML, the Comisión de Evaluación minutes and
  the Segundo Tribunal Ambiental ruling.
- `data/seia/gold/` holds the ST5 ICSARA observation text (125 round-1, 46 round-2, with
  round-2 links); the public labels are in `.agents/skills/corpus/seia/gold*`.
- Missing on purpose or impossible:
  - Cerrillos Res. Ex. 0641 (tier 1): e-SEIA returns an error for the file, in a browser too.
  - Ten tier-2 notices (radio notices, notifications): shown only as e-SEIA pages, low value.
  - The three DIAs' annex attachments, about 1.1 GB: held back for the Git LFS storage quota.
- How it was done, and the scripts to repeat it: `data/seia/README.md`, "How the documents
  were obtained".

## Open PRs and issues

| PR / issue | State | What is left |
|---|---|---|
| #7, #11, #14, #27 | Merged | Benchmark write-up, its correction, data/seia pointers |
| This PR | Open | This note and the corpus "Where the documents are" section; the `data/seia` pointer (35c5570 on seba) moves to 0fab852 or later with the next teammate push |
| #33 (HIF-15, another session) | Open | Cites data/seia dad3397; waits for that pointer move |
| ADR-0014 | Proposed | A person accepts it |
| Linear | Not written | Linear writes are frozen (wrong workspace); paste the text below once lifted |

## Decisions made

- No user-agent spoofing and no CAPTCHA solving: e-SEIA files were downloaded through a
  person's browser; signed documents through infofirma, which serves honest scripts.
- DIA annexes held back until someone confirms the LFS quota has room.

## Next steps

1. Build the benchmark runner: run the checker on ST5's original DIA and score it against the
   26 round-1 ICSARA observations labelled as catchable before filing (`gold-st5-icsara1.md`).
2. If the LFS quota allows, fetch the DIA annexes (`data/seia/README.md`, method 3).
3. Extend the labels to the round-2 links and to Cerrillos.

## Traps

- `seia.sea.gob.cl` returns HTTP 500 to scripts; do not try to work around it. Use
  infofirma for signed documents (`docId` comes from the redirect of `documento.php`).
- Pull `data/seia` with `GIT_LFS_SKIP_SMUDGE=1` unless you need the files: it carries
  about 2 GB of geodata plus the documents.
- Brave holds `.html` downloads behind a prompt, and a background tab's timers slow to
  about one a minute.

## Linear text (to paste when the freeze lifts)

Comment for the SEIA benchmark issue or project:

> SEIA benchmark documents are in `data/seia` at 0fab852: 267 of 278 rows (192 of 193
> ground truth) for Cerrillos, ST5 and EDCSCL11, signed documents as HTML plus XML, adenda
> attachments, ST5 DIA chapters, Tribunal ruling. Missing: Cerrillos Res. Ex. 0641 (e-SEIA
> cannot serve it), ten minor notices, the DIA annexes (1.1 GB, LFS quota). Method and
> scripts: `data/seia/README.md`. Hand-off: `docs/handoffs/2026-12-05_seia-benchmark-documents.md`.

New issue, "Benchmark runner: score the checker against ST5's ICSARA":

> Run our checker on ST5's original DIA (`data/seia/docs/2161802015/evaluacion/002_Declaración_de_impacto_ambiental_DIA/`) and
> score its findings against the 26 round-1 ICSARA observations labelled catchable before
> filing (`.agents/skills/corpus/seia/gold-st5-icsara1.md`). Output: caught X of 26, with
> the matching per observation, so the demo shows a measured number.
> Acceptance: a command prints the score and per-observation matches; a test pins the score
> format on a small fixture; it runs without `data/seia` by skipping with a clear message.
