import { act, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { EvaluadorGuide } from "./EvaluadorGuide";
import fixtureJson from "./fixture.json";
import { SUBMISSION_SLOT } from "./submission";
import type { PrecedentsFixture } from "./types";

const fixture = fixtureJson as PrecedentsFixture;

describe("EvaluadorGuide", () => {
  beforeEach(() => {
    localStorage.clear();
  });
  afterEach(() => {
    vi.useRealTimers();
  });

  it("prepares the guide for a moment, then shows the received filing and the agent's brief", () => {
    const finding = fixture.findings[0];
    if (finding === undefined) throw new Error("the fixture has no findings");
    localStorage.setItem(
      SUBMISSION_SLOT,
      JSON.stringify({
        submitted_at: "2026-12-06T10:05:00-03:00",
        project: {
          nombre: "Datacenter ST5",
          instrumento: "DIA",
          tipologia: "ñ.3",
          comuna: "Pudahuel",
        },
        fields: [],
        chapters: {},
        dispositions: { [finding.id]: "descartado" },
      })
    );
    vi.useFakeTimers();
    render(<EvaluadorGuide fixture={fixture} />);
    expect(screen.getByText("Preparando tu guía…")).toBeInTheDocument();
    act(() => {
      vi.advanceTimersByTime(1200);
    });
    expect(screen.queryByText("Preparando tu guía…")).not.toBeInTheDocument();
    expect(screen.getByText("Ingreso recibido · Datacenter ST5")).toBeInTheDocument();
    expect(screen.getByText("Autorrevisión del titular adjunta")).toBeInTheDocument();
    expect(screen.getByText("Información adicional del agente")).toBeInTheDocument();
    expect(screen.getByText("Temas frecuentes en expedientes comparables")).toBeInTheDocument();
    // The titular's answers never act on the evaluador's guide: no buttons to dispose.
    expect(screen.queryByRole("button", { name: "Revisado" })).not.toBeInTheDocument();
  });

  it("without a filing says so and still renders the brief and the outline", () => {
    render(<EvaluadorGuide fixture={fixture} prepareMs={0} />);
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Guía de revisión");
    expect(
      screen.getByText("Aún no hay un ingreso enviado desde Nuevo ingreso.")
    ).toBeInTheDocument();
    for (const p of fixture.precedents) expect(screen.getByText(p.name)).toBeInTheDocument();
    expect(screen.getByText("Temas frecuentes en expedientes comparables")).toBeInTheDocument();
  });
});
