# Tipología letters in the inventory (LETRA_TIPOLOGIA)
- Sources: `data/seed/seia/proyectos_seia.csv` (snapshot 2026-12-02, see `docs/data/seia-seed.md`), RSEIA art. 3 consolidated text (LeyChile, DS 40/2012 MMA, idNorma 1053563), Ley 21.813 art. 44 via reforms.md
- Last verified: 2026-12-06
- Confidence: second-hand

The letters and counts are computed from the official snapshot; the two-list reading is ours,
not documented upstream.

The upstream e-SEIA ships **two tipología list versions** (`ID_LISTA_TIPOLOGIA` 1 and 2) and
the same letter can mean different things in each. Examples: `a.5` is "Acueductos" in list 1
but list 2 uses `a.7` for it; `i.1` is "Extracción de pozos o canteras" in list 1 but
"Proyectos de desarrollo minero sobre 5.000 ton/mes" in list 2; `ñ.3` is explosives in list 1
and flammables in list 2. Never read a letter's meaning from one row: check which list the row
came from, or expect both meanings.

More traps:

- `t.` and `u.` in the inventory are **entry routes, not project types** ("Ingreso voluntario",
  subsoil concessions; `t.` 349 rows, `u.` 119). Do not confuse `t.` with the desalination
  letter Ley 21.813 adds to art. 10 from 2027-11-13 (reforms.md).
- A handful of rows carry the bare category letter (`f.`, `g.`, `i.`, `l.`, one row each)
  instead of a subletter.
- `NOMBRE_TIPOLOGIA` text varies within a single letter and list (typos, old thresholds,
  "puedan"/"pueden"): the name is not a controlled vocabulary.
- The radioactive letters are a sharp case of the two-list trap. **Official RSEIA art. 3**
  (consolidated text; confidence **official**, LeyChile): ñ.2 is explosive substances, ñ.6 is
  **production, storage, disposal or reuse of radioactive substances**, and ñ.7 is their
  **overland transport**. The snapshot's list-1 rows disagree: they put radioactive
  production at `ñ.2` and label **both** `ñ.6` (5 rows) and `ñ.7` (2 rows) "Transporte por
  medios terrestres de sustancias radiactivas" — the ñ.7 rows even misspell it
  "radioactivas". Never take the ñ meaning from a snapshot row; use RSEIA art. 3.
- `ñ.5` in the official text is overland transport of toxic, explosive, flammable, corrosive
  or reactive substances at ≥ 2,500 t/day for a semester or more.
- Letters `f.2` (vías de navegación) and `q.` (aplicación masiva de químicos) are in the
  official catalog but have zero rows in the snapshot.
- Data centers have **no tipología of their own**: they enter case by case, in practice via
  ñ.3 (flammable storage of diesel) — see benchmark-cases.md. The project uses `x.1` as a
  conventional letter for data centers in the similares demo and its fixtures; `x.` does not
  exist upstream.
