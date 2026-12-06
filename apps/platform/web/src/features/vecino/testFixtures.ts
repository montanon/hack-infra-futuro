// Test data shared by the vecino screen's tests: a case, its windows, and the address that opens it.
import type { Case, CaseParticipation, ParticipationWindow, Project } from "./data";

export const STEP: Case["history"][number] = {
  seq: 1,
  kind: "step",
  event: "admit",
  actor: "sea",
  from_state: "filed",
  to_state: "admitted",
  legal_source: "RSEIA art. 31",
  guards: [],
  inferred: false,
  kernel_sha256: "a".repeat(64),
  recorded_at: "2026-12-06T04:00:00Z",
  occurred_at: "2023-10-31T15:00:00Z",
};

export const CASE: Case = {
  id: 5,
  state: "admitted",
  mode: "live",
  version: 1,
  facts: [],
  kernel_sha256: "a".repeat(64),
  history: [STEP],
  enabled: [],
};

export const OPEN: ParticipationWindow = {
  id: 31,
  kind: "pac",
  round: 1,
  opens_on: "2026-11-20",
  closes_on: "2026-12-20",
  status: "open",
  observations: 2,
  closed_by_sea: false,
};

export const UPCOMING: ParticipationWindow = {
  ...OPEN,
  id: 32,
  round: 2,
  opens_on: "2027-01-10",
  closes_on: "2027-02-10",
  status: "upcoming",
  observations: 0,
};

export const CLOSED: ParticipationWindow = {
  ...OPEN,
  id: 30,
  kind: "pcpi",
  round: null,
  opens_on: "2024-01-05",
  closes_on: "2024-03-05",
  status: "closed",
  observations: 1,
};

export const withWindows = (windows: ParticipationWindow[]): CaseParticipation => ({
  case_id: 5,
  project_id: 9,
  project_name: "Línea Sintética",
  expediente_name: "Línea Sintética EIA",
  windows,
});

export function openCase(id = 5) {
  window.history.replaceState(null, "", `/?screen=vecino&caso=${String(id)}`);
}

/** The case's project, with made-up names and the shape of Kimal's figures. */
export const PROJECT: Project = {
  id: 9,
  name: "Línea Sintética",
  regions: [
    { code: 2, name: "Antofagasta", roman: "II" },
    { code: 13, name: "Metropolitana", roman: "RM" },
  ],
  comunas: [
    { cut: "02101", name: "Antofagasta", region_code: 2 },
    { cut: "13101", name: "Santiago", region_code: 13 },
    { cut: "13102", name: "Cerrillos", region_code: 13 },
  ],
  expedientes: [
    {
      name: "Línea Sintética EIA",
      seia_id: 1,
      instrument: "EIA",
      typology_name: "Líneas de transmisión eléctrica de alto voltaje",
      typology_letter: "b",
      titular_name: "Transmisora Sintética S.A.",
      investment_usd: "1480000000",
      url: "https://seia.sea.gob.cl/expediente/1",
      filed_on: "2023-10-31",
      qualified_on: null,
      listing_status: "En Calificación",
      region_label: null,
      lat: null,
      lon: null,
      location_quality: "none",
    },
  ],
};
