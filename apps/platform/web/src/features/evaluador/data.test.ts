import { describe, expect, it } from "vitest";

import { evaluadorNextMove } from "./data";
import { ADMITTED, DECLARE_INADMISSIBLE, FILED } from "./fixtures";

describe("evaluadorNextMove", () => {
  it("is the first move of «Ahora te toca»", () => {
    expect(evaluadorNextMove(FILED)).toEqual({ label: "Admitir a trámite" });
  });

  it("is nothing when only exceptional moves are offered, or none (a real expediente)", () => {
    expect(evaluadorNextMove({ ...FILED, enabled: [DECLARE_INADMISSIBLE] })).toBeNull();
    expect(evaluadorNextMove({ ...ADMITTED, mode: "replay", enabled: [] })).toBeNull();
  });
});
