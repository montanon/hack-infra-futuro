import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { CaseTimeline } from "./CaseTimeline";
import { FILED } from "./fixtures";

const STEP = FILED.history[0];

describe("CaseTimeline", () => {
  it("shows an assumption row as its legal source text, not as a step", () => {
    if (STEP === undefined) throw new Error("fixture");
    render(
      <CaseTimeline
        entries={[
          {
            ...STEP,
            seq: 1,
            kind: "assumption",
            event: null,
            actor: null,
            to_state: null,
            legal_source: "La réplica parte del ingreso registrado en e-SEIA.",
          },
          { ...STEP, seq: 2 },
        ]}
      />
    );

    const items = within(screen.getByRole("list", { name: "Historia del caso" })).getAllByRole(
      "listitem"
    );
    expect(items[0]).toHaveTextContent("La réplica parte del ingreso registrado en e-SEIA.");
    expect(items[0]).not.toHaveTextContent("Fundamento");
    expect(items[1]).toHaveTextContent("Ingresar EIA");
  });

  it("dates a step by when it happened, not when the platform recorded it", () => {
    if (STEP === undefined) throw new Error("fixture");
    const day = new Intl.DateTimeFormat("es-CL", { dateStyle: "medium" });
    render(
      <CaseTimeline
        entries={[
          { ...STEP, seq: 1, occurred_at: "2023-10-31T15:00:00Z" },
          { ...STEP, seq: 2, occurred_at: null },
        ]}
      />
    );

    const items = within(screen.getByRole("list", { name: "Historia del caso" })).getAllByRole(
      "listitem"
    );
    expect(items[0]).toHaveTextContent(day.format(new Date("2023-10-31T15:00:00Z")));
    expect(items[0]).not.toHaveTextContent(day.format(new Date(STEP.recorded_at)));
    // No date of its own: the step falls back to when it was recorded.
    expect(items[1]).toHaveTextContent(day.format(new Date(STEP.recorded_at)));
  });
});
