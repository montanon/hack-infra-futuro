// Cases as the API returns them, for the workspace's tests.
import type { Case, CaseSummary } from "@/api/client";

type Step = Case["history"][number];

function step(seq: number, event: string, extra: Partial<Step> = {}): Step {
  return {
    seq,
    kind: "step",
    event,
    actor: "titular",
    from_state: "to_be_filed",
    to_state: "filed",
    legal_source: "Ley 19.300",
    guards: [],
    inferred: false,
    kernel_sha256: "abc",
    occurred_at: null,
    recorded_at: "2026-12-06T12:00:00Z",
    ...extra,
  };
}

const KIMAL = { id: 10, name: "Kimal – Lo Aguirre" };

/** The real Kimal expediente, replayed. */
export const REAL: CaseSummary = {
  id: 1,
  mode: "replay",
  imported: true,
  forked: false,
  state: "rca_favourable",
  version: 315,
  project: KIMAL,
  seia_id: 2147000000,
  last_step_at: "2025-03-01T12:00:00Z",
};

/** The newest simulation of Kimal, forked from step 142: the titular has to file the Adenda. */
export const FORK: CaseSummary = {
  id: 41,
  mode: "simulation",
  imported: false,
  forked: true,
  state: "awaiting_adenda",
  version: 143,
  project: KIMAL,
  seia_id: null,
  last_step_at: "2026-12-06T13:00:00Z",
  next_deadline: "2026-12-12",
  business_days_left: 4,
};

/** An older simulation of Kimal. */
export const OLDER: CaseSummary = {
  ...FORK,
  id: 38,
  state: "admitted",
  last_step_at: "2026-12-05T13:00:00Z",
  next_deadline: null,
  business_days_left: null,
};

/** A seeded DIA simulation that waits on the SEA. */
export const ST5: CaseSummary = {
  id: 7,
  mode: "simulation",
  imported: false,
  forked: false,
  state: "filed",
  version: 2,
  project: { id: 20, name: "Datacenter ST5" },
  seia_id: 2160000001,
  last_step_at: "2026-12-04T13:00:00Z",
  next_deadline: "2026-12-30",
  business_days_left: 1,
};

export const SUMMARIES = [FORK, OLDER, ST5, REAL];

const base = { facts: [], kernel_sha256: "abc", version: 1 };

export const DETAILS = {
  1: {
    ...base,
    id: 1,
    mode: "replay",
    state: "rca_favourable",
    history: [step(1, "file_eia")],
    // The API lists moves on a replay case too; the workspace never offers them.
    enabled: [
      {
        event: "withdraw",
        inferred: false,
        legal_source: "x",
        missing_guards: [],
        to_state: "withdrawn",
      },
    ],
  },
  41: {
    ...base,
    id: 41,
    mode: "simulation",
    state: "awaiting_adenda",
    facts: ["is_eia"],
    history: [
      {
        ...step(1, ""),
        kind: "assumption",
        event: null,
        actor: null,
        to_state: null,
        legal_source: "simulación desde el paso 142 del expediente real #1",
      },
      step(2, "file_eia"),
    ],
    enabled: [
      {
        event: "withdraw",
        inferred: false,
        legal_source: "x",
        missing_guards: [],
        to_state: "withdrawn",
      },
      {
        event: "file_adenda",
        inferred: false,
        legal_source: "RSEIA art. 50",
        missing_guards: [],
        to_state: "adenda_review",
      },
    ],
  },
  38: {
    ...base,
    id: 38,
    mode: "simulation",
    state: "admitted",
    history: [step(1, "file_eia")],
    enabled: [],
  },
  7: {
    ...base,
    id: 7,
    mode: "simulation",
    state: "filed",
    history: [step(1, "file_dia", { recorded_at: "2026-12-06T15:00:00Z" })],
    enabled: [
      {
        event: "withdraw",
        inferred: false,
        legal_source: "x",
        missing_guards: [],
        to_state: "withdrawn",
      },
    ],
  },
} satisfies Record<number, Case>;
