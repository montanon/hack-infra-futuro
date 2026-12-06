# 0023. Score similarity deterministically over the shared kernel's expediente columns
- Status: Accepted
- Date: 2026-12-06
- Linear: HIF-37

- Accepted 2026-12-06 (HIF-186): implemented in `packages/similares/hif_similares/matching.py` and `weights.py`.
## Context

HIF-37 must decide which SEIA projects are "similar" to a query, and must declare the reason
for every match (an acceptance criterion shared by J1 and J3). The shared kernel (ADR-0020)
already models each e-SEIA expediente with exactly the dimensions similarity needs:
`typology_letter`, `instrument`, `listing_status`, `region_label`, `comunas_text`,
`filed_on`/`qualified_on`, `investment_usd` and a geographic `location` (ADR-0019's seed
snapshot feeds it). There is no rich description to embed. The problems that matter are
typology-driven (which agencies observe, on which topics), while territorial context is
place-driven (which municipality, which watershed, airport proximity). At hackathon scale the
corpus of fully mined expedientes is three data centers in the Metropolitan Region, so
sophisticated ranking is untestable; what is testable is a transparent rule. An earlier draft
of this layer carried its own `seia_projects` table; the shared kernel made that duplication,
so this layer reads the kernel and adds no table of its own.

## Decision

We will score candidates deterministically with a fixed weight table
(`hif_similares/weights.py`, summing to 100): tipología exacta 35 / misma letra 20, misma
comuna 25 / misma región 15, mismo instrumento 15, mismo estado 10 / misma clase de outcome 5,
año cercano 10/5, costo cercano 5/2. A dimension absent on either side scores zero — never an
error. The input is a typed `Subject`, built either from a query (point + tipología, comuna
supplied by the caller; no reverse geocoding) or from an existing expediente row, so J1 and
J3 share the criterion. Selection walks a degradation ladder — same comuna + exact tipología,
then drop comuna (same región), then nationwide exact tipología, then tipología letter-family
— stopping at the first stage with enough results, and the response always records the stage
reached and what was widened. No machine learning: an explainable score makes the required
per-match reason free. Known limitation, accepted consciously: the outcome-class table only
recognises "Aprobado"/"Rechazado"; the kernel's other listing statuses score that dimension
as zero. The inventory load (the seed snapshot through the kernel's import machinery) never
writes `titular_name`: matching does not need it.

## Alternatives considered

- **A parallel `seia_projects` table owned by this layer**: rejected — dev's shared kernel
  (ADR-0020) already carries every needed column; a second copy of the same inventory splits
  one fact across two tables.
- **Embeddings over project names/sector**: rejected — untestable with three mined
  expedientes, opaque reasons, and the inventory has no descriptions worth embedding.
- **Pure geospatial radius search**: rejected — problems follow typology more than distance;
  radius stays available as context, not as the ranking signal.
- **Reverse geocoding the query point inside the service**: rejected — the caller (J1) already
  resolves the comuna for territorial restrictions (HIF-45); duplicating geometry in this
  service splits one decision across two components.

## Consequences

Changing a weight or a ladder stage is an ADR-level decision: tests pin the weight sum, the
twin-score of 100, the ladder stages and the tie-breaks (`tests/similares/test_matching.py`).
The criterion is shared by J1 and J3 by construction. When the corpus grows beyond data
centers in the RM the weights can be revisited with evidence; until then the honest coverage
report matters more than ranking finesse.
