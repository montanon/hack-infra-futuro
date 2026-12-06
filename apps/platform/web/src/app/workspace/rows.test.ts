import { describe, expect, it } from "vitest";

import { DETAILS, FORK, OLDER, REAL, ST5, SUMMARIES } from "./fixtures";
import {
  collapse,
  deadlineText,
  defaultNextMove,
  detailTargets,
  instrumentOf,
  matches,
  modeLabel,
  originLine,
  sortRows,
} from "./rows";
import { stageChip } from "./stages";

describe("a workspace row", () => {
  it("names the mode as EXPEDIENTE REAL or SIMULACIÓN", () => {
    expect(modeLabel(REAL)).toBe("EXPEDIENTE REAL");
    expect(modeLabel(FORK)).toBe("SIMULACIÓN");
  });

  it("tells simulations apart by their fork point or start date", () => {
    expect(originLine(FORK, DETAILS[41])).toBe("#41 · desde el paso 142");
    expect(originLine(ST5, DETAILS[7])).toBe("#7 · iniciada el 6 dic");
    expect(originLine(ST5, undefined)).toBe("#7");
  });

  it("reads the instrument from the facts or the filing step", () => {
    expect(instrumentOf(DETAILS[41])).toBe("EIA");
    expect(instrumentOf(DETAILS[7])).toBe("DIA");
    expect(instrumentOf(DETAILS[38])).toBe("EIA");
    expect(instrumentOf(undefined)).toBeNull();
  });

  it("writes the deadline with its business days", () => {
    expect(deadlineText(FORK)).toBe("Participación cierra el 12 dic · 4 días hábiles");
    expect(deadlineText(ST5)).toBe("Participación cierra el 30 dic · 1 día hábil");
    expect(deadlineText(OLDER)).toBeNull();
  });

  it("puts every state in one of the seven stages or marks where it ended", () => {
    expect(stageChip("awaiting_adenda")).toEqual({ step: 4, label: "ICSARA y Adenda" });
    expect(stageChip("rca_favourable")).toEqual({ step: 6, label: "Calificación (RCA)" });
    expect(stageChip("withdrawn")).toEqual({ label: "Terminó: el titular desistió" });
  });
});

describe("Te toca", () => {
  it("is an enabled move on the ordinary path, never withdrawing", () => {
    expect(defaultNextMove(DETAILS[41])).toEqual({ label: "Presentar la Adenda" });
    expect(defaultNextMove(DETAILS[7])).toBeNull();
  });

  it("skips a move whose requirements are missing", () => {
    const blocked = {
      ...DETAILS[41],
      enabled: DETAILS[41].enabled.map((m) => ({ ...m, missing_guards: ["pdf"] })),
    };
    expect(defaultNextMove(blocked)).toBeNull();
  });
});

describe("the list", () => {
  it("collapses older simulations of the same project", () => {
    const { main, older } = collapse(SUMMARIES);
    expect(main.map((r) => r.id)).toEqual([41, 7, 1]);
    expect(older.map((r) => r.id)).toEqual([38]);
  });

  it("fetches at most 20 cases in detail", () => {
    const many = Array.from({ length: 30 }, (_, i) => ({
      ...ST5,
      id: i + 100,
      project: { id: i + 100, name: `Proyecto ${String(i)}` },
    }));
    expect(detailTargets(many)).toHaveLength(20);
  });

  it("searches by name, ignoring accents and case, or by SEIA id", () => {
    expect(matches(FORK, "kimal")).toBe(true);
    expect(matches(FORK, "LO AGUIRRE")).toBe(true);
    expect(matches(ST5, "2160000001")).toBe(true);
    expect(matches(ST5, "kimal")).toBe(false);
    expect(matches(ST5, "  ")).toBe(true);
  });

  it("sorts by deadline (none last), by last step or by name", () => {
    expect(sortRows([OLDER, ST5, FORK], "plazo").map((r) => r.id)).toEqual([41, 7, 38]);
    expect(sortRows([ST5, FORK, OLDER], "paso").map((r) => r.id)).toEqual([41, 38, 7]);
    expect(sortRows([FORK, ST5], "nombre").map((r) => r.id)).toEqual([7, 41]);
  });
});
