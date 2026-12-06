import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import fixtureJson from "./fixture.json";
import { RunChip } from "./RunChip";
import type { PrecedentsFixture } from "./types";

const stub = fixtureJson as PrecedentsFixture;

describe("RunChip", () => {
  it("labels stub data", () => {
    render(<RunChip fixture={{ ...stub, run: { ...stub.run, model: "STUB" } }} />);
    expect(screen.getByText("Datos de ejemplo")).toBeInTheDocument();
  });

  it("says when no run is recorded instead of formatting an empty date", () => {
    render(
      <RunChip fixture={{ ...stub, run: { ...stub.run, model: "gpt-test", recorded_at: "" } }} />
    );
    expect(screen.getByText(/Aún no hay una corrida del modelo/)).toBeInTheDocument();
  });

  it("names the run's date, time and model in Chile's time zone", () => {
    const run = {
      recorded_at: "2026-12-06T10:05:00-03:00",
      model: "gpt-test",
      input: "DIA original",
    };
    render(<RunChip fixture={{ ...stub, run }} />);
    expect(screen.getByText(/Experimento ejecutado el 6 de diciembre de 2026/)).toHaveTextContent(
      "con gpt-test sobre la DIA original de ST5"
    );
  });
});
