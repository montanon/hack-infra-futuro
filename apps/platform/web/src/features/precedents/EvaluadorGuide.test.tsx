import { act, render, screen, within } from "@testing-library/react";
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

  it("shows the recorded SEIA evaluator benchmark with model, date and metrics", () => {
    render(<EvaluadorGuide fixture={fixture} prepareMs={0} />);
    const section = screen.getByRole("region", {
      name: "Evaluador multipaso SEIA · corrida grabada",
    });
    const bench = within(section);
    expect(
      bench.getByText(/Corrida offline ejecutada el 6 de diciembre de 2026/)
    ).toBeInTheDocument();
    expect(bench.getAllByText(/GPT-6 Luna/).length).toBeGreaterThan(0);
    expect(bench.getAllByText("0,279").length).toBeGreaterThan(0);
    expect(bench.getAllByText("0,235").length).toBeGreaterThan(0);
    expect(bench.getAllByText("0,431").length).toBeGreaterThan(0);
    expect(bench.getAllByText("0,565").length).toBeGreaterThan(0);
    expect(bench.getAllByText("0,023").length).toBeGreaterThan(0);
    expect(
      bench.getByText("Sin duplicados + chequeos + consenso de 3 + verificación")
    ).toBeInTheDocument();
    expect(bench.getByText("falló")).toBeInTheDocument();
    expect(bench.getByText("ST5 es un caso de desarrollo, no de test limpio.")).toBeInTheDocument();
  });

  it("shows a fallback notice when no evaluator benchmark snapshot is available", () => {
    render(<EvaluadorGuide fixture={fixture} prepareMs={0} benchmark={null} />);
    expect(screen.getByText("Sin corrida grabada del evaluador multipaso.")).toBeInTheDocument();
    expect(
      screen.queryByText("Variantes medidas en Datacenter ST5 (ronda 1, 6 de diciembre de 2026)")
    ).not.toBeInTheDocument();
  });
});
