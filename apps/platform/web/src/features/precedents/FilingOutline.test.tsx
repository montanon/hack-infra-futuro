import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { FilingOutline } from "./FilingOutline";
import type { Chapter, Finding, PrecedentsFixture, ThemeId } from "./types";

const chapters: Chapter[] = [
  { id: "descripcion_proyecto", number: 1, title: "Descripción de proyecto" },
  { id: "normativa", number: 2, title: "Normativa ambiental aplicable" },
  { id: "pas", number: 3, title: "Permisos ambientales sectoriales" },
];

const finding = (
  id: string,
  theme: ThemeId,
  status: Finding["status"],
  weight: number
): Finding => ({
  id,
  theme,
  status,
  advice: `Consejo ${id}`,
  where: status === "no_encontrado" ? null : "Cap. 1, 1.5.1",
  precedent: { expediente: "2155167505", project: "Data Center X", problem_id: id, quote: "q" },
  weight,
});

const fixture = {
  chapters,
  findings: [
    finding("d1", "descripcion_proyecto", "cubierto", 1),
    finding("d2", "descripcion_proyecto", "cubierto", 1),
    finding("d3", "descripcion_proyecto", "parcial", 1),
    finding("d4", "descripcion_proyecto", "no_encontrado", 1),
    finding("p1", "pas", "no_encontrado", 9),
    finding("p2", "pas", "parcial", 2),
  ],
  reveal: [{ finding_id: "p1", sea_obs_id: "R1-7", sea_text: "El SEA pidió el PAS 140." }],
} as unknown as PrecedentsFixture;

/** Only the first chapter's findings: the short-outline tests count notes on one chapter. */
const firstChapter = {
  ...fixture,
  findings: fixture.findings.filter((f) => f.theme === "descripcion_proyecto"),
};

const chapterTitles = () => screen.getAllByRole("heading", { level: 3 }).map((h) => h.textContent);

describe("FilingOutline (titular)", () => {
  it("shows labelled counts for every chapter, and says so when one has no findings", () => {
    render(<FilingOutline fixture={fixture} mode="titular" dispositions={{}} />);
    expect(screen.getByText(/2 cubiertas/)).toBeInTheDocument();
    expect(screen.getAllByText(/1 no encontrada$/)).toHaveLength(2);
    expect(screen.getByText("Sin solicitudes comparables")).toBeInTheDocument();
    expect(screen.getByText("Consejo d4")).toBeInTheDocument();
    expect(screen.getByText("Consejo p1")).toBeInTheDocument();
    expect(screen.queryByText("Foco del agente")).not.toBeInTheDocument();
  });

  it("lets the titular mark a note and filters by status", () => {
    const onDispose = vi.fn();
    render(
      <FilingOutline
        fixture={fixture}
        mode="titular"
        dispositions={{ d4: "revisado" }}
        onDispose={onDispose}
      />
    );
    fireEvent.click(screen.getByRole("button", { name: /No encontrado/ }));
    expect(screen.queryByText("Consejo d3")).not.toBeInTheDocument();
    const note = screen.getByText("Consejo p1").closest("li");
    if (note === null) throw new Error("note not rendered");
    fireEvent.click(within(note).getByRole("button", { name: "Descartar" }));
    expect(onDispose).toHaveBeenCalledWith("p1", "descartado");
    // d4 is resolved: collapsed to one line with an undo.
    fireEvent.click(screen.getByRole("button", { name: "Deshacer" }));
    expect(onDispose).toHaveBeenCalledWith("d4", null);
  });
});

describe("FilingOutline (titular, short outline)", () => {
  it("folds covered notes to one line and caps each chapter at three open notes", () => {
    render(<FilingOutline fixture={firstChapter} mode="titular" dispositions={{}} />);
    // d4, d3 full; d1 as a one-line row; d2 behind the toggle.
    expect(screen.queryByText("Consejo d2")).not.toBeInTheDocument();
    const row = screen.getByRole("button", { name: /Cubierto.*Consejo d1.*Cap\. 1, 1\.5\.1/ });
    expect(row).toHaveAttribute("aria-expanded", "false");
    const quotes = () => screen.getAllByText(/^Lo que el SEA pidió a/).length;
    expect(quotes()).toBe(2);
    fireEvent.click(row);
    expect(quotes()).toBe(3);
    expect(screen.getByRole("button", { name: "Contraer" })).toHaveAttribute(
      "aria-expanded",
      "true"
    );

    fireEvent.click(screen.getByRole("button", { name: "Ver 1 más" }));
    expect(screen.getByText("Consejo d2")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Ver menos" }));
    expect(screen.queryByText("Consejo d2")).not.toBeInTheDocument();
  });

  it("lets the next note in once one is answered", () => {
    render(
      <FilingOutline fixture={firstChapter} mode="titular" dispositions={{ d4: "revisado" }} />
    );
    expect(screen.getByText("Consejo d2")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /^Ver \d+ más$/ })).not.toBeInTheDocument();
  });
});

describe("FilingOutline (evaluador)", () => {
  it("orders chapters and notes by weight, read-only, dispositions collapsed", () => {
    render(
      <FilingOutline fixture={fixture} mode="evaluador" dispositions={{ p1: "descartado" }} />
    );
    expect(screen.getByText("Temas frecuentes en expedientes comparables")).toBeInTheDocument();
    expect(chapterTitles()).toEqual([
      "Cap. 3 · Permisos ambientales sectoriales",
      "Cap. 1 · Descripción de proyecto",
      "Cap. 2 · Normativa ambiental aplicable",
    ]);
    const advices = screen.getAllByText(/^Consejo p/).map((el) => el.textContent);
    expect(advices).toEqual(["Consejo p1", "Consejo p2"]);
    expect(screen.queryByRole("button", { name: "Revisado" })).not.toBeInTheDocument();
    expect(screen.getByText("Declarado por el titular (no verificado)")).toBeInTheDocument();
    expect(screen.getAllByText(/^Dónde mirar en la DIA/).length).toBe(6);
  });
});
