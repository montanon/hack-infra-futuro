# Savings model: formula, inputs, assumptions
- Sources: https://www.uss.cl/noticias/uss-costo-permisologia-chile/, https://www.cnnchile.com/negocios/permisologia-costo-chile-3-mil-millones-2025-empleos-bloqueados/, https://www.sea.gob.cl/noticias/sea-cierra-2025-con-record-historico-aprobacion-ambiental-supera-usd41500-millones, https://api.worldbank.org/v2/country/CHL/indicator/NY.GDP.MKTP.CD?format=json&date=2022:2025, https://seia.sea.gob.cl/expediente/newPlazos.php?modo=ficha&id_expediente=2161802015, https://seia.sea.gob.cl/expediente/newPlazos.php?modo=ficha&id_expediente=2160211381, https://prisma.sofofa.cl/articulos/observaciones-no-consideradas-en-el-seia, our gold labels (gold-st5-icsara1.md, gold-st5-adenda.md, gold-kimal-icsara1.md)
- Last verified: 2026-12-06
- Confidence: unverified
This is **our model**, not a finding: it combines sourced inputs with one assumption we flag,
so the file is **unverified** and the pitch must say "estimación" next to every output. The
inputs are in `permitting-delays.md`, `seia-investment.md` and `../seia/`.
## Traps first
- **A saving here is avoided economic loss, not cash in the titular's account.** It uses the
  USS definition of the cost of delay (lost value of projects that start late).
- **The measured part is thin.** `σ` rests on two cases (one DIA, one EIA) and `q` on model-vs-model labels
  (Claude Opus 5.5 both times; no person reviewed them). Say so on the slide ("2 casos de referencia").
- **Nobody has measured the effect of recommendations on ICSARA rounds.** `q` is built from "what
  a pre-filing check could catch", which is an upper-bound idea of what is *preventable*, not what a
  user will *do*. The low scenario (0) is real: if no round disappears, no days are saved.
- **Do not add scopes.** The model covers only the days a titular spends answering ICSARAs and
  Adendas. It leaves out citizen participation (+159 / +234 days), appeals and courts (the Dominga
  case), and post-RCA sector permits.
## Formula (show this on screen)
```
Ahorro anual ≈ C × σ × q
C = costo anual de los retrasos de evaluación ambiental     US$ 2.960 M     (USS ICEP 2025)
σ = fracción del tiempo calendario en que el proyecto está suspendido  0,67 a 0,69  (2 expedientes)
q = fracción de esos días que una recomendación previa evita   0 / 13% / 34%   (escenarios)
```
| Scenario | q | Result (σ = 0.68) | Share of C | Share of 2025 GDP |
|---|---|---|---|---|
| Low: no round disappears | 0% | **US$0** | 0% | 0% |
| **Base: one check before filing** | **13%** | **US$262 M a year** | 8.8% | 0.07% |
| High: checks before filing and before each Adenda (ST5) | 34% | **US$684 M a year** | 23% | 0.19% |
Range for the slide: **US$260-680 M a year**, with 0 as the conservative case. Between σ = 0.67 and
0.69 the base moves by only ±4 M, so show σ as 0.68.
## Inputs
| Input | Value | Kind | Where it comes from |
|---|---|---|---|
| C | US$2,960 M (2025; US$2,200 M in 2024) | **sourced**, second-hand | USS ICEP 2025, 2026-05-19. The lowest published estimate is OTEI's "above US$1,300 M" (2025, partial): using it as C scales every row by 0.44 |
| σ | 0.69 (ST5, 253 of 368 calendar days suspended) and 0.67 (Kimal - Lo Aguirre, 497 of 744) | **sourced**, official e-SEIA Plazos views read via our corpus; N = 2 | `../seia/benchmark-cases.md`, `../seia/benchmark-kimal-lo-aguirre.md` |
| Assumption on σ | The suspended share of the USS-measured cost equals the suspended share of calendar time in the two cases | **assumption** | ICEP counts delay past legal terms, which also includes PAC, appeals and the SEA's own time |
| q, base | 13%: ST5 would save 33.5 of 253 suspended days if the 26 of 125 round-1 observations a check could catch (21%) disappeared (proportional effort); Kimal's detectable share is 12.8% (about 217 of 1,697) | **derived** from our labels, second-hand | `../seia/gold-st5-adenda.md` (table "Where the suspended days went"), `../seia/gold-kimal-icsara1.md` |
| q, high | 34%: ST5 with a check at filing and another at the Adenda (about 86 of 253 days) | **derived**, second-hand, one case | `../seia/gold-st5-adenda.md` |
| q, low | 0%: if "rounds are the unit", removing items does not remove a round | **derived**, from the same table | `../seia/gold-st5-adenda.md` |
## Cross-check: bottom-up, with one stated assumption
`Ahorro = I × r × (T × σ × q) / 365`, where `I` is investment approved in a year (**US$41,530 M**,
2025, SEA, official), `T` the average real duration (**304 days** for a DIA and **790** for an
EIA, USS 2025) and `r` the yearly cost of having capital idle.
- **`r = 5%` is an assumption.** No study read gives the rate. It matches the order of magnitude of
  USS's own result: US$2,960 M against the US$61,000 M of delayed projects on 2026-05-05 is 4.9%
  (our division; the two figures are from different dates and universes). Show 5% as "supuesto".
- Result with σ = 0.68: **DIA-like T = 304: US$153 M (q = 13%) to US$400 M (q = 34%)**; **EIA-like T = 790:
  US$397 M to US$1,039 M**. The top-down range (262-684) sits inside this one. The two are
  not independent (both use USS and the same σ), so they agree on scale, not on truth.
- **Unit economics (assumption `r = 5%`):** one month of delay on a US$1,000 M project costs about
  **US$4.2 M** (1,000 × 0.05 / 12). For Kimal (EIA, 497 suspended days) a 13% reduction is 64.6 days, about
  US$8.8 M per US$1,000 M of investment; at 34%, 169 days, about US$23 M.
## What the slide can say, and what it cannot
- Can: "Con una sola revisión previa al ingreso, la estimación base es de **US$260 M al año** (rango
  0 a 680 M)", with the formula and the three input sources visible.
- Can: "Hoy un titular espera, en dos casos reales, el 67-69% del tiempo respondiendo observaciones."
- Cannot: say the platform "ahorrará US$X". It is an estimate of what could be avoided; no pilot exists.
- Cannot: use "0.9% del PIB" as the savings. That is the whole cost; the model says what part is addressable.
- **Open:** the SEA's Plazos dashboard has `días de suspensión` for every project since 2011. Pulling it
  would replace `σ` (N = 2) with a national average and is the best next step; it was not
  readable by automated fetch.
