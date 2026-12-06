import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { emptyReport, fullReport } from "@/test/similaresFixtures";

import { SimilaresReport } from "./SimilaresReport";
import { coverageLabel } from "./similaresLabels";
import { SIN_EVIDENCIA } from "./similaresReportMarkdown";

describe("SimilaresReport", () => {
  it("renders the six sections in order", () => {
    render(<SimilaresReport report={fullReport()} />);
    const headings = screen.getAllByRole("heading", { level: 4 }).map((h) => h.textContent);
    expect(headings.slice(0, 6)).toEqual([
      "1. Proyectos similares",
      "2. Historial de cada expediente",
      "3. Línea de tiempo unificada",
      "4. Catálogo unificado de problemas",
      "5. Predicción",
      "6. Cobertura del resultado",
    ]);
  });

  it("renders the similars table with score and reasons", () => {
    render(<SimilaresReport report={fullReport()} />);
    expect(screen.getByText("2161802015")).toBeInTheDocument();
    expect(screen.getByText("42")).toBeInTheDocument();
    expect(screen.getByText("misma comuna")).toBeInTheDocument();
    expect(screen.getByText("misma tipología exacta")).toBeInTheDocument();
  });

  it("renders each reason as its own chip", () => {
    render(<SimilaresReport report={fullReport()} />);
    const chips = document.querySelectorAll(".similar-reason");
    expect([...chips].slice(0, 2).map((c) => c.textContent)).toEqual([
      "misma comuna",
      "misma tipología exacta",
    ]);
  });

  it("shows estado as a chip with the outcome of the map legend", () => {
    render(<SimilaresReport report={fullReport()} />);
    const chip = screen.getByText("Aprobado", { selector: ".similar-estado" });
    expect(chip).toHaveAttribute("data-outcome", "aprobado");
    expect(chip).toHaveClass("similar-estado--aprobado");
    const other = screen.getByText("No calificado", { selector: ".similar-estado" });
    expect(other).toHaveAttribute("data-outcome", "unknown");
  });

  it("labels coverage in words, never the raw value", () => {
    render(<SimilaresReport report={fullReport()} />);
    expect(screen.getAllByText("Sin expediente minado").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Con expediente minado").length).toBeGreaterThan(0);
    expect(coverageLabel("sin_expediente")).toBe("Sin expediente minado");
    expect(coverageLabel("full")).toBe("Con expediente minado");
  });

  it("reports hover and click on a similar card by id", () => {
    const onHoverSimilar = vi.fn();
    const onSelectSimilar = vi.fn();
    render(
      <SimilaresReport
        report={fullReport()}
        onHoverSimilar={onHoverSimilar}
        onSelectSimilar={onSelectSimilar}
      />
    );
    const card = screen.getAllByTestId("similar-card")[0]!;
    fireEvent.mouseEnter(card);
    expect(onHoverSimilar).toHaveBeenLastCalledWith("2161802015");
    fireEvent.mouseLeave(card);
    expect(onHoverSimilar).toHaveBeenLastCalledWith(null);
    fireEvent.click(card);
    expect(onSelectSimilar).toHaveBeenCalledWith("2161802015");
  });

  it("renders the expediente actuaciones ordered in time with doc type, date, agency and hito", () => {
    render(<SimilaresReport report={fullReport()} />);
    const history = screen.getByRole("region", { name: "Expediente 2161802015" });
    const rows = [...history.querySelectorAll("tbody tr")];
    expect(rows.map((r) => r.querySelector("td")?.textContent)).toEqual(["2", "40", "41", "113"]);
    expect(screen.getByText("ICSARA 1")).toBeInTheDocument();
    expect(screen.getByText("2024-05-24")).toBeInTheDocument();
    expect(screen.getAllByText("Servicio de Evaluación Ambiental").length).toBeGreaterThan(0);
    // an actuación without a date is shown, never dropped
    expect(screen.getByText("sin fecha")).toBeInTheDocument();
  });

  it("declares a similar without expediente instead of skipping it", () => {
    render(<SimilaresReport report={fullReport()} />);
    const missing = screen.getByRole("region", { name: "Expediente 9999999999" });
    expect(missing).toHaveTextContent("expediente no disponible");
  });

  it("renders the unified timeline with the median days", () => {
    render(<SimilaresReport report={fullReport()} />);
    expect(screen.getByText("46")).toBeInTheDocument();
    expect(screen.getByText(/2161802015: 2024-05-24/)).toBeInTheDocument();
  });

  it("renders the problem catalog grouped by theme and kind with citations", () => {
    render(<SimilaresReport report={fullReport()} />);
    expect(screen.getByText("pas")).toBeInTheDocument();
    expect(screen.getByText("permiso faltante")).toBeInTheDocument();
    expect(
      screen.getAllByText("expediente 2161802015, actuación 40, problema R1-C3-1").length
    ).toBeGreaterThan(0);
  });

  it("renders the prediction with its citations", () => {
    render(<SimilaresReport report={fullReport()} />);
    expect(screen.getByText("Días hasta la RCA:")).toBeInTheDocument();
    expect(screen.getByText("253")).toBeInTheDocument();
    // every prevalence entry names the expedientes behind its fraction
    expect(
      screen.getByText("approved: 67% (2 expediente(s): 2143763121, 2161802015)")
    ).toBeInTheDocument();
    expect(screen.getByText("rejected: 33% (1 expediente(s): 2152236746)")).toBeInTheDocument();
  });

  it("always shows the coverage box, listing sin_expediente, sin_problemas and widened", () => {
    render(<SimilaresReport report={fullReport()} />);
    const coverage = screen.getByRole("complementary", { name: "Cobertura del resultado" });
    expect(coverage).toHaveTextContent("9999999999");
    expect(coverage).toHaveTextContent("2143763121");
    expect(coverage).toHaveTextContent("ninguno");
  });

  it("declares sin evidencia in every empty section, never silently omitting one", () => {
    render(<SimilaresReport report={emptyReport()} />);
    const mentions = screen.getAllByText(new RegExp(SIN_EVIDENCIA));
    // similares, expedientes, timeline, catalog + the two predicted numbers + problemas esperados
    expect(mentions.length).toBeGreaterThanOrEqual(6);
    // the coverage box is still there and explains why the report is empty
    const coverage = screen.getByRole("complementary", { name: "Cobertura del resultado" });
    expect(coverage).toHaveTextContent("no comparable project in the inventory");
    expect(coverage).toHaveTextContent("comuna, region, tipologia exacta");
  });

  describe("copiar informe", () => {
    const writeText = vi.fn<(text: string) => Promise<void>>().mockResolvedValue(undefined);

    beforeEach(() => {
      writeText.mockClear();
      Object.defineProperty(navigator, "clipboard", {
        value: { writeText },
        configurable: true,
      });
    });

    it("copies the whole report as one markdown document", () => {
      render(<SimilaresReport report={fullReport()} />);
      fireEvent.click(screen.getByRole("button", { name: "Copiar informe" }));
      expect(writeText).toHaveBeenCalledOnce();
      const markdown = writeText.mock.calls[0]![0];
      expect(markdown).toContain("# Informe de proyectos similares");
      expect(markdown).toContain("## 1. Proyectos similares");
      expect(markdown).toContain("## 6. Cobertura del resultado");
      expect(markdown).toContain("2161802015");
      expect(markdown).toContain("actuación 40");
      expect(markdown).toContain("Similares sin expediente disponible: 9999999999");
    });

    it("confirms the copy", async () => {
      render(<SimilaresReport report={fullReport()} />);
      fireEvent.click(screen.getByRole("button", { name: "Copiar informe" }));
      expect(await screen.findByRole("button", { name: "Informe copiado" })).toBeInTheDocument();
    });
  });
});
