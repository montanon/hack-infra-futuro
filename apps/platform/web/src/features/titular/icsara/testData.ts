// Synthetic ICSARAs for the workspace's tests: no real observation text, no people.
import type { Case, Icsara } from "../data";
import { AWAITING } from "../fixtures";

type Step = Case["history"][number];
type Observation = Icsara["observations"][number];

/** 346 observations over three chapters (48, 91 and 207), numbered 1..346 like the real one. */
export function bigIcsara(id = 7, sequence = 1): Icsara {
  const chapters: [string, string, number][] = [
    ["I", "Descripción del proyecto", 48],
    ["II", "Línea de base", 91],
    ["III", "Predicción de impactos", 207],
  ];
  const observations: Observation[] = [];
  for (const [chapter_no, chapter_title, count] of chapters) {
    for (let i = 0; i < count; i++) {
      const n = observations.length + 1;
      observations.push({
        id: 1000 + n,
        obs_key: `R${String(sequence)}-${chapter_no}-${String(n)}`,
        chapter_no,
        chapter_title,
        number: String(n),
        text: `Texto de la observación ${String(n)}.`,
      });
    }
  }
  return { id, sequence, kind: "icsara", answer_due_on: "2027-02-15", observations };
}

const step = (seq: number, event: Step["event"], from: Step["from_state"], to: Step["to_state"]) =>
  ({
    seq,
    kind: "step",
    actor: "sea",
    legal_source: "RSEIA art. 38",
    guards: [],
    inferred: false,
    kernel_sha256: "f".repeat(64),
    recorded_at: "2026-12-06T05:00:00Z",
    occurred_at: "2026-12-01T13:00:00Z",
    event,
    from_state: from,
    to_state: to,
  }) satisfies Step;

/** Admitted, the SEA has not issued an ICSARA yet. */
export const ADMITTED: Case = {
  ...AWAITING,
  state: "admitted",
  history: AWAITING.history.slice(0, 2),
  enabled: AWAITING.enabled.filter((m) => m.event === "withdraw"),
};

/** The titular filed the Adenda of the first ICSARA. */
export const FILED: Case = {
  ...AWAITING,
  state: "adenda_review",
  history: [...AWAITING.history, step(3, "file_adenda", "awaiting_adenda", "adenda_review")],
  enabled: [],
};

/** The SEA issued a second ICSARA after the first Adenda. */
export const SECOND_ROUND: Case = {
  ...AWAITING,
  history: [...FILED.history, step(4, "issue_icsara", "adenda_review", "awaiting_adenda")],
};

/** The real expediente, replayed: read-only. */
export const REPLAY: Case = { ...AWAITING, mode: "replay", enabled: [] };
