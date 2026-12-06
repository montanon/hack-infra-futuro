import { describe, expect, it } from "vitest";

import {
  OUTCOMES,
  OUTCOME_FULL_LABELS,
  OUTCOME_LABELS,
  dominantOutcome,
  tallyOutcomes,
} from "@/map/outcomes";
import type { Outcome, OutcomeHolder } from "@/map/outcomes";

function withStatus(status: Outcome): OutcomeHolder {
  return { status };
}

describe("OUTCOMES", () => {
  it("is exactly the SEA's three published statuses, plus unknown", () => {
    expect(OUTCOMES).toEqual(["aprobado", "en_calificacion", "no_aprobado", "unknown"]);
  });

  it("names every outcome for the reader, with a short label", () => {
    for (const outcome of OUTCOMES) {
      expect(OUTCOME_LABELS[outcome].length).toBeGreaterThan(0);
    }
  });

  it("never shortens the not-approved bucket to a claim it cannot support", () => {
    expect(OUTCOME_LABELS.no_aprobado).not.toMatch(/rechazado/i);
  });

  it("keeps the publisher's full wording available behind the short label", () => {
    expect(OUTCOME_FULL_LABELS.no_aprobado).toContain("revocados");
    expect(OUTCOME_FULL_LABELS.no_aprobado).toContain("desistidos");
  });
});

describe("tallyOutcomes", () => {
  it("counts the projects per outcome, with every outcome present even at zero", () => {
    const tally = tallyOutcomes([
      withStatus("aprobado"),
      withStatus("aprobado"),
      withStatus("no_aprobado"),
    ]);
    expect(tally).toEqual({ aprobado: 2, no_aprobado: 1, en_calificacion: 0, unknown: 0 });
  });
});

describe("dominantOutcome", () => {
  it("is the outcome most of the projects reached", () => {
    const projects = [withStatus("no_aprobado"), withStatus("aprobado"), withStatus("aprobado")];
    expect(dominantOutcome(projects)).toBe("aprobado");
  });

  it("breaks a tie in the declared outcome order, so the symbol never flickers", () => {
    const projects = [withStatus("no_aprobado"), withStatus("aprobado")];
    // Same count: the first outcome in OUTCOMES wins, deterministically.
    expect(dominantOutcome(projects)).toBe(
      OUTCOMES.find((o) => o === "aprobado" || o === "no_aprobado")
    );
  });

  it("has nothing to report for an empty set", () => {
    expect(dominantOutcome([])).toBeUndefined();
  });
});
