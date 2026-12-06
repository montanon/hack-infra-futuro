import { describe, expect, it } from "vitest";

import { parseChoices, saveEdit, withState } from "./icsaraDraft";

describe("the evaluador's choices on a proposed observation", () => {
  it("saving an edit on an undecided proposal keeps it undecided", () => {
    expect(saveEdit(undefined, " Texto editado ")).toEqual({
      state: "pendiente",
      text: "Texto editado",
    });
    expect(saveEdit({ state: "incluida" }, "Nuevo")).toEqual({ state: "incluida", text: "Nuevo" });
  });

  it("an empty edit falls back to the agent's draft", () => {
    expect(saveEdit({ state: "pendiente", text: "x" }, "   ")).toBeNull();
    expect(saveEdit({ state: "incluida", text: "x" }, "")).toEqual({ state: "incluida" });
  });

  it("undo and discard keep the evaluador's edit", () => {
    const edited = { state: "incluida", text: "Mi versión" } as const;
    expect(withState(edited, "pendiente")).toEqual({ state: "pendiente", text: "Mi versión" });
    expect(withState(edited, "descartada")).toEqual({ state: "descartada", text: "Mi versión" });
    expect(withState({ state: "incluida" }, "pendiente")).toBeNull();
  });

  it("reads a stored undecided edit back", () => {
    expect(parseChoices(JSON.stringify({ F1: { state: "pendiente", text: "t" } }))).toEqual({
      F1: { state: "pendiente", text: "t" },
    });
  });
});
