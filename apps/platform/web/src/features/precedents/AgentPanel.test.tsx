import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { AgentPanel } from "./AgentPanel";
import fixtureJson from "./fixture.json";
import type { PrecedentsFixture } from "./types";
import { READING_AT, VERDICT_AT, playbackAt, type Playback } from "./usePlayback";

const stub = fixtureJson as PrecedentsFixture;

function at(fixture: PrecedentsFixture, ms: number, skip = vi.fn()): Playback {
  return { ...playbackAt(fixture, ms), skip, restart: vi.fn() };
}

const recorded: PrecedentsFixture = {
  ...stub,
  run: { recorded_at: "2026-12-06T10:05:00-03:00", model: "gpt-test", input: "DIA original" },
  subject: { ...stub.subject, icsara_rounds: 3, days_to_rca: 400 },
  measured: {
    ...stub.measured,
    total: 125,
    matched: 40,
    matched_detectable: 30,
    detectable_total: 60,
  },
};

describe("AgentPanel", () => {
  it("labels stub data and hides the stats whose numbers are null", () => {
    const fixture: PrecedentsFixture = {
      ...stub,
      run: { ...stub.run, model: "STUB" },
      measured: { ...stub.measured, matched: null, matched_detectable: null },
      subject: { ...stub.subject, icsara_rounds: null, days_to_rca: null },
    };
    render(<AgentPanel fixture={fixture} playback={at(fixture, 0)} />);
    expect(screen.getByText("Datos de ejemplo")).toBeInTheDocument();
    expect(screen.queryByText(/coinciden con advertencias/)).not.toBeInTheDocument();
    expect(screen.queryByText(/hasta la RCA/)).not.toBeInTheDocument();
    expect(screen.getByText(/observaciones en su primer ICSARA/)).toHaveTextContent(
      String(fixture.subject.icsara1_total)
    );
  });

  it("shows the run chip and the measured stats from the fixture", () => {
    render(<AgentPanel fixture={recorded} playback={at(recorded, 0)} />);
    expect(screen.getByText(/Experimento ejecutado el 6 de diciembre de 2026/)).toHaveTextContent(
      "con gpt-test sobre la DIA original de ST5"
    );
    expect(screen.getByText("40 de 125")).toBeInTheDocument();
    expect(screen.getByText("30 de las 60 detectables antes del ingreso")).toBeInTheDocument();
    expect(screen.getByText(/3 rondas de ICSARA · 400 días hasta la RCA/)).toBeInTheDocument();
  });

  it("logs each chapter read with its counts while the foco reads", () => {
    render(<AgentPanel fixture={stub} playback={at(stub, READING_AT)} />);
    expect(screen.getByText("Leyendo…")).toBeInTheDocument();
    const first = [...stub.chapters].sort((a, b) => a.number - b.number)[0];
    expect(first).toBeDefined();
    const n = (s: string) =>
      stub.findings.filter((f) => f.theme === first?.id && f.status === s).length;
    const line = screen.getByText(new RegExp(`^Cap\\. ${String(first?.number)} · `));
    if (n("cubierto") + n("parcial") + n("no_encontrado") > 0) {
      expect(line).toHaveTextContent(`${String(n("no_encontrado"))} no encontrada`);
    } else {
      expect(line).toHaveTextContent("sin temas en el precedente");
    }
    const used = stub.precedents.filter((p) => p.used).length;
    const banner =
      used === 1
        ? "Basado en 1 expediente comparable con primer ICSARA (RM)."
        : `Basado en ${String(used)} expedientes comparables con primer ICSARA (RM).`;
    expect(screen.getByText(banner)).toBeInTheDocument();
    for (const p of stub.precedents) {
      expect(screen.getByText(p.name)).toBeInTheDocument();
    }
  });

  it("says the verdict at the end and offers only Repetir", () => {
    const missing = stub.findings.filter((f) => f.status === "no_encontrado").length;
    render(<AgentPanel fixture={stub} playback={at(stub, VERDICT_AT)} />);
    expect(
      screen.getByText(new RegExp(`^${String(missing)} temas? que el SEA pidió`))
    ).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Saltar al resultado" })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Repetir" })).toBeInTheDocument();
    expect(screen.getByText(/No es un acto del SEA/)).toBeInTheDocument();
  });

  it("skips to the result on request", () => {
    const skip = vi.fn();
    render(<AgentPanel fixture={stub} playback={at(stub, 0, skip)} />);
    fireEvent.click(screen.getByRole("button", { name: "Saltar al resultado" }));
    expect(skip).toHaveBeenCalledOnce();
  });
});
