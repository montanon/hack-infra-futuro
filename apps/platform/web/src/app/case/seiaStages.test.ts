import { describe, expect, it } from "vitest";

import {
  ENDED_HERE,
  STAGE_OF,
  STAGES,
  caseStages,
  endedLabel,
  type CaseState,
  type HistoryRow,
  type StageId,
} from "./seiaStages";

function row(seq: number, from: string, to: string, at: Partial<HistoryRow> = {}): HistoryRow {
  return {
    seq,
    kind: "step",
    event: "admit",
    actor: "sea",
    from_state: from,
    to_state: to,
    guards: [],
    inferred: false,
    kernel_sha256: "a".repeat(64),
    legal_source: "RSEIA art. 31",
    occurred_at: null,
    recorded_at: "2026-12-06T12:00:00Z",
    ...at,
  };
}

const ALL_STATES = Object.keys(STAGE_OF) as CaseState[];
const index = (id: StageId) => STAGES.findIndex((s) => s.id === id);

describe("the seven SEIA stages", () => {
  it("are named in Spanish, in the order a case goes through them", () => {
    expect(STAGES.map((s) => s.label)).toEqual([
      "Ingreso",
      "Admisión",
      "Evaluación",
      "ICSARA y Adenda",
      "Informe final (ICE)",
      "Calificación (RCA)",
      "Después de la RCA",
    ]);
  });

  it.each<[StageId, CaseState[]]>([
    ["ingreso", ["idea", "pertinencia_requested", "to_be_filed", "not_required", "outside_seia"]],
    ["admision", ["filed", "inadmissible"]],
    ["evaluacion", ["admitted", "early_terminated", "reposicion_pending"]],
    ["icsara", ["awaiting_adenda", "adenda_review", "new_participation_round"]],
    ["ice", ["ice_issued", "awaiting_permit", "delay_denounced"]],
    [
      "calificacion",
      [
        "rca_favourable",
        "rca_unfavourable",
        "deemed_approved",
        "reversed_to_favourable",
        "reversed_to_unfavourable",
        "rca_firm_favourable",
        "rca_firm_unfavourable",
      ],
    ],
    [
      "despues",
      [
        "reclamacion_on_favourable",
        "tribunal_on_unfavourable",
        "cassation_on_annulment_favourable",
        "executing",
        "sanction_procedure",
        "rca_lapsed",
        "rca_revoked",
      ],
    ],
  ])("puts the %s states on their stage", (stage, states) => {
    for (const state of states) expect(STAGE_OF[state], state).toBe(stage);
  });

  it("marks exactly one stage, the state's own, for every state of the kernel", () => {
    expect(ALL_STATES.length).toBeGreaterThan(50);
    for (const state of ALL_STATES) {
      const stages = caseStages(state, []);
      expect(stages).toHaveLength(7);
      const here = stages.filter((s) => s.status === "current" || s.status === "stopped");
      expect(here, state).toHaveLength(1);
      expect(here[0]?.id, state).toBe(STAGE_OF[state]);
      const at = index(STAGE_OF[state]);
      stages.forEach((s, i) => {
        if (i < at) expect(s.status, `${state} ${s.id}`).toBe("done");
        if (i > at) expect(s.status, `${state} ${s.id}`).toBe("upcoming");
      });
    }
  });

  it("stops off-ramp states with a Spanish 'Terminó aquí' and keeps the others going", () => {
    for (const state of ALL_STATES) {
      const here = caseStages(state, []).find(
        (s) => s.status !== "done" && s.status !== "upcoming"
      );
      if (state in ENDED_HERE) {
        expect(here?.status, state).toBe("stopped");
        expect(here?.ended, state).toMatch(/^Terminó aquí: \S/);
      } else {
        expect(here?.status, state).toBe("current");
        expect(here?.ended, state).toBeNull();
      }
    }
    expect(endedLabel("withdrawn")).toBe("Terminó aquí: El titular desistió");
    expect(endedLabel("admitted")).toBeNull();
    for (const state of [
      "withdrawn",
      "inadmissible",
      "early_terminated",
      "returned",
      "not_required",
      "outside_seia",
    ] as const)
      expect(ENDED_HERE[state], state).toBeDefined();
  });

  it("stops a withdrawal on the stage the case was in when the titular withdrew", () => {
    const history = [
      row(1, "filed", "admitted"),
      row(2, "admitted", "awaiting_adenda"),
      row(3, "awaiting_adenda", "withdrawn", { event: "withdraw", actor: "titular" }),
    ];
    const stages = caseStages("withdrawn", history);
    const stopped = stages.find((s) => s.status === "stopped");
    expect(stopped?.id).toBe("icsara");
    expect(stopped?.ended).toBe("Terminó aquí: El titular desistió");
    expect(stages.slice(index("icsara") + 1).every((s) => s.status === "upcoming")).toBe(true);
  });

  it("dates each visited stage by its first step, legal time first, recording time otherwise", () => {
    const history = [
      row(1, "to_be_filed", "filed", { occurred_at: "2023-03-20T15:00:00Z" }),
      row(2, "filed", "admitted", { occurred_at: null, recorded_at: "2023-04-02T15:00:00Z" }),
      row(3, "admitted", "admitted", { occurred_at: "2023-05-01T15:00:00Z" }),
      row(4, "admitted", "awaiting_adenda", { occurred_at: "2023-06-10T15:00:00Z" }),
    ];
    const dates = Object.fromEntries(
      caseStages("awaiting_adenda", history).map((s) => [s.id, s.date])
    );
    expect(dates).toEqual({
      ingreso: "2023-03-20T15:00:00Z",
      admision: "2023-03-20T15:00:00Z",
      evaluacion: "2023-04-02T15:00:00Z",
      icsara: "2023-06-10T15:00:00Z",
      ice: null,
      calificacion: null,
      despues: null,
    });
  });
});
