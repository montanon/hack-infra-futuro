// Test data shaped like the API's answers. Synthetic: no real people, no SEA text.
import type { Case, Move, QueueCase } from "./data";

export const ADMIT: Move = {
  event: "admit",
  to_state: "admitted",
  legal_source: "Fuente de prueba A",
  missing_guards: [],
  inferred: false,
};

export const DECLARE_INADMISSIBLE: Move = {
  event: "declare_inadmissible",
  to_state: "inadmissible",
  legal_source: "Fuente de prueba B",
  missing_guards: ["falta_informacion_relevante"],
  inferred: false,
};

export const FILED: Case = {
  id: 4,
  state: "filed",
  version: 1,
  facts: [],
  kernel_sha256: "0".repeat(64),
  history: [
    {
      seq: 1,
      kind: "step",
      event: "file_eia",
      actor: "titular",
      from_state: "to_be_filed",
      to_state: "filed",
      legal_source: "Fuente de prueba C",
      guards: [],
      inferred: false,
      kernel_sha256: "0".repeat(64),
      recorded_at: "2026-12-05T12:00:00Z",
    },
  ],
  enabled: [ADMIT, DECLARE_INADMISSIBLE],
};

export const ADMITTED: Case = {
  ...FILED,
  state: "admitted",
  version: 2,
  history: [
    ...FILED.history,
    {
      seq: 2,
      kind: "step",
      event: "admit",
      actor: "sea",
      from_state: "filed",
      to_state: "admitted",
      legal_source: "Fuente de prueba A",
      guards: [],
      inferred: false,
      kernel_sha256: "0".repeat(64),
      recorded_at: "2026-12-05T13:00:00Z",
    },
  ],
  enabled: [],
};

export const QUEUE: QueueCase[] = [
  { id: 1, project: "Proyecto sin plazo", state: "filed", businessDaysLeft: null },
  { id: 2, project: "Proyecto lejano", state: "adenda_review", businessDaysLeft: 30 },
  { id: 3, project: "Proyecto urgente", state: "admitted", businessDaysLeft: 2 },
  { id: 5, project: "Proyecto vencido", state: "admitted", businessDaysLeft: -1 },
];
