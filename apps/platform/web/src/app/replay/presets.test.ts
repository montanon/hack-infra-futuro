import { describe, expect, it } from "vitest";

import { aCase, step } from "../case/testFixtures";
import { simulationPresets } from "./presets";

/** An EIA's own history: filed, admitted, two ICSARA rounds, two Adendas. */
const EIA_HISTORY = [
  step(1, { event: "file_eia", from_state: "to_be_filed", to_state: "filed" }),
  step(2, { event: "admit", occurred_at: "2023-04-02T15:00:00Z" }),
  step(7, {
    event: "issue_icsara",
    to_state: "awaiting_adenda",
    occurred_at: "2023-08-10T15:00:00Z",
  }),
  step(9, { event: "file_adenda", to_state: "adenda_review", occurred_at: "2024-01-15T15:00:00Z" }),
  step(12, {
    event: "issue_icsara",
    to_state: "awaiting_adenda",
    occurred_at: "2024-05-03T15:00:00Z",
  }),
  step(14, {
    event: "file_adenda",
    to_state: "adenda_review",
    occurred_at: "2024-09-01T15:00:00Z",
  }),
];

describe("simulationPresets", () => {
  it("offers each preset at the seq of the first step that reached it, with its day", () => {
    expect(simulationPresets(aCase({ history: EIA_HISTORY }).history)).toEqual([
      { key: "admitted", label: "Recién admitido", seq: 2, day: "2 abr 2023" },
      { key: "icsara", label: "Con ICSARA emitido", seq: 7, day: "10 ago 2023" },
      { key: "adenda", label: "Adenda presentada", seq: 9, day: "15 ene 2024" },
    ]);
  });

  it("hides the presets whose step never happened: a DIA admitted without ICSARA", () => {
    const dia = [
      step(1, { event: "file_dia", from_state: "to_be_filed", to_state: "filed" }),
      step(3, { event: "admit", occurred_at: "2025-06-11T15:00:00Z" }),
    ];
    expect(simulationPresets(dia)).toEqual([
      { key: "admitted", label: "Recién admitido", seq: 3, day: "11 jun 2025" },
    ]);
  });

  it("ignores refused steps and leaves the day out when the step has none", () => {
    const history = [
      step(2, { kind: "rejection", event: "admit" }),
      step(4, { event: "admit", occurred_at: null }),
    ];
    expect(simulationPresets(history)).toEqual([
      { key: "admitted", label: "Recién admitido", seq: 4, day: null },
    ]);
  });

  it("offers nothing for an empty history", () => {
    expect(simulationPresets([])).toEqual([]);
  });
});
