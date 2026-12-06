import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { emptyReport, fullReport } from "@/test/similaresFixtures";

import { SimilaresReport } from "./SimilaresReport";
import { coverageLabel } from "./similaresLabels";

describe("SimilaresReport", () => {
  it("renders the seven sections in order", () => {
    render(<SimilaresReport report={fullReport()} />);
    const headings = screen.getAllByRole("heading", { level: 4 }).map((h) => h.textContent);
    expect(headings.slice(0, 7)).toEqual([
      "1. Proyectos similares",
      "2. Historial de cada expediente",
      "3. Línea de tiempo unificada",
      "4. Catálogo unificado de problemas",
      "5. Predicción",
      "6. Observaciones y rechazos de los similares",
      "7. Cobertura del resultado",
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

  it("lists only the expedientes that have a history", () => {
    render(<SimilaresReport report={fullReport()} />);
    expect(screen.queryByRole("region", { name: "Expediente 9999999999" })).toBeNull();
    expect(screen.getByRole("region", { name: "Expediente 2161802015" })).toBeInTheDocument();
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
    expect(
      screen.getByText("mediana 253 días (fuente: expedientes minados, 2 proyectos)")
    ).toBeInTheDocument();
    // every prevalence entry names the expedientes behind its fraction, in Spanish
    expect(
      screen.getByText("Aprobado 67 % (2 expediente(s): 2143763121, 2161802015)")
    ).toBeInTheDocument();
    expect(screen.getByText("Rechazado 33 % (1 expediente(s): 2152236746)")).toBeInTheDocument();
    expect(screen.queryByText(/approved|rejected/)).toBeNull();
  });

  it("names the inventory and the downloaded documents as sources", () => {
    const report = fullReport();
    report.prediction.dias_hasta_rca = {
      value: 200,
      source: "inventario",
      citations: [
        { expediente: "1", actuacion_row: null, problem_id: null, source: "inventario" },
        { expediente: "2", actuacion_row: null, problem_id: null, source: "inventario" },
      ],
    };
    report.prediction.icsara_rounds = {
      value: 1,
      source: "documentos",
      citations: [
        { expediente: "3", actuacion_row: null, problem_id: null, source: "documentos" },
        { expediente: "4", actuacion_row: null, problem_id: null, source: "documentos" },
      ],
    };
    render(<SimilaresReport report={report} />);
    expect(
      screen.getByText("mediana 200 días (fuente: inventario, 2 proyectos)")
    ).toBeInTheDocument();
    expect(
      screen.getByText("mediana 1 (fuente: documentos descargados, 2 proyectos)")
    ).toBeInTheDocument();
    expect(screen.getByText("expediente 1 (inventario)")).toBeInTheDocument();
    expect(screen.getByText("expediente 3 (documentos descargados)")).toBeInTheDocument();
  });

  it("always shows the coverage box, listing sin_expediente, sin_problemas and widened", () => {
    render(<SimilaresReport report={fullReport()} />);
    const coverage = screen.getByRole("complementary", { name: "Cobertura del resultado" });
    expect(coverage).toHaveTextContent("9999999999");
    expect(coverage).toHaveTextContent("2143763121");
    expect(coverage).toHaveTextContent("ninguno");
  });

  it("never says sin evidencia and omits empty sections for an empty report", () => {
    const { container } = render(<SimilaresReport report={emptyReport()} />);
    expect(container.textContent).not.toMatch(/sin evidencia/i);
    const headings = screen.getAllByRole("heading", { level: 4 }).map((h) => h.textContent);
    expect(headings).toEqual(["1. Cobertura del resultado"]);
    expect(screen.getByText("0 de 0 similares tienen expediente minado")).toBeInTheDocument();
    const coverage = screen.getByRole("complementary", { name: "Cobertura del resultado" });
    expect(coverage).toHaveTextContent("no comparable project in the inventory");
    expect(coverage).toHaveTextContent("comuna, region, tipologia exacta");
  });

  it("ends the coverage section with how many similars have a mined expediente", () => {
    render(<SimilaresReport report={fullReport()} />);
    expect(screen.getByText("1 de 2 similares tienen expediente minado")).toBeInTheDocument();
  });

  it("shows the name as title and a muted titular, tipología and year line", () => {
    const report = fullReport();
    const first = report.similars[0]!;
    report.similars[0] = {
      ...first,
      name: "Parque Solar Sintético",
      titular: "Titular SpA",
      typology_name: "Energía",
      presented_year: 2021,
    };
    render(<SimilaresReport report={report} />);
    expect(screen.getByText("Parque Solar Sintético")).toBeInTheDocument();
    expect(screen.getByText("Titular SpA · Energía · 2021")).toBeInTheDocument();
  });

  it("calls onOpenFicha with the e-SEIA id as a number", () => {
    const onOpenFicha = vi.fn();
    render(<SimilaresReport report={fullReport()} onOpenFicha={onOpenFicha} />);
    fireEvent.click(screen.getAllByRole("button", { name: "Ver ficha" })[0]!);
    expect(onOpenFicha).toHaveBeenCalledWith(2161802015);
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
      expect(markdown).toContain("## 7. Cobertura del resultado");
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
