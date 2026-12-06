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
  mode: "live",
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
      occurred_at: null,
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
      occurred_at: null,
      recorded_at: "2026-12-05T13:00:00Z",
    },
  ],
  enabled: [],
};

const at = (day: number) => `2026-12-0${String(day)}T12:00:00Z`;

export const QUEUE: QueueCase[] = [
  {
    id: 1,
    project: "Sin plazo, antiguo",
    state: "filed",
    lastStepAt: at(1),
    imported: true,
    businessDaysLeft: null,
  },
  {
    id: 6,
    project: "Sin plazo, reciente",
    state: "filed",
    lastStepAt: at(4),
    imported: false,
    businessDaysLeft: null,
  },
  {
    id: 2,
    project: "Proyecto lejano",
    state: "adenda_review",
    lastStepAt: at(2),
    imported: false,
    businessDaysLeft: 30,
  },
  {
    id: 3,
    project: "Proyecto urgente",
    state: "admitted",
    lastStepAt: at(3),
    imported: false,
    businessDaysLeft: 2,
  },
  {
    id: 5,
    project: "Proyecto vencido",
    state: "admitted",
    lastStepAt: at(3),
    imported: false,
    businessDaysLeft: -1,
  },
];
