import { describe, expect, it } from "vitest";

import { emptyReport, fullReport } from "@/test/similaresFixtures";

import { reportToMarkdown, SIN_EVIDENCIA } from "./similaresReportMarkdown";

describe("reportToMarkdown", () => {
  it("serializes the whole report as one markdown document with the six sections in order", () => {
    const markdown = reportToMarkdown(fullReport());
    const positions = [
      "# Informe de proyectos similares",
      "## 1. Proyectos similares",
      "## 2. Historial de cada expediente",
      "## 3. Línea de tiempo unificada",
      "## 4. Catálogo unificado de problemas",
      "## 5. Predicción",
      "## 6. Cobertura del resultado",
    ].map((heading) => markdown.indexOf(heading));
    expect(positions.every((p) => p >= 0)).toBe(true);
    expect(positions).toEqual([...positions].sort((a, b) => a - b));
  });

  it("carries the similars, their ordered actuaciones, the timeline and the citations", () => {
    const markdown = reportToMarkdown(fullReport());
    expect(markdown).toContain(
      "| 2161802015 | 42 | misma comuna, misma tipología exacta | completa |"
    );
    expect(markdown).toContain("| 2 | 2024-04-12 | Presentación EIA | titular | presentacion |");
    expect(markdown).toContain("| 41 | sin fecha | Oficio sin fecha | DGA | — |");
    // ordered by row, not by the order they were listed in
    expect(markdown.indexOf("| 2 |")).toBeLessThan(markdown.indexOf("| 40 |"));
    expect(markdown.indexOf("| 40 |")).toBeLessThan(markdown.indexOf("| 41 |"));
    expect(markdown).toContain("| icsara_1 | 3 | 46 | días calendario desde presentación |");
    expect(markdown).toContain("expediente 2161802015, actuación 40, problema R1-C3-1");
    expect(markdown).toContain("Días hasta la RCA: 253");
    expect(markdown).toContain(
      "approved: 67% (citas: expediente 2143763121; expediente 2161802015), rejected: 33% (citas: expediente 2152236746)"
    );
  });

  it("declares the similar without expediente", () => {
    const markdown = reportToMarkdown(fullReport());
    expect(markdown).toContain(
      `### Expediente 9999999999\n\n_ ${SIN_EVIDENCIA} (expediente no disponible)._`
    );
  });

  it("lists the coverage: widened criteria, sin_expediente and sin_problemas", () => {
    const markdown = reportToMarkdown(fullReport());
    expect(markdown).toContain("- Similares sin expediente disponible: 9999999999");
    expect(markdown).toContain("- Similares sin problemas minados: 2143763121");
    expect(markdown).toContain("- Criterios ampliados: ninguno");
  });

  it("declares sin evidencia in every section of an empty report", () => {
    const markdown = reportToMarkdown(emptyReport());
    for (const heading of [
      "## 1. Proyectos similares",
      "## 2. Historial de cada expediente",
      "## 3. Línea de tiempo unificada",
      "## 4. Catálogo unificado de problemas",
    ]) {
      const start = markdown.indexOf(heading);
      expect(start).toBeGreaterThanOrEqual(0);
      const rest = markdown.slice(start);
      expect(rest).toContain(SIN_EVIDENCIA);
    }
    expect(markdown).toContain(`- Días hasta la RCA: ${SIN_EVIDENCIA}.`);
    expect(markdown).toContain(`- Rondas ICSARA esperadas: ${SIN_EVIDENCIA}.`);
    expect(markdown).toContain("- Criterios ampliados: comuna, region, tipologia exacta");
    expect(markdown).toContain("no comparable project in the inventory");
  });
});
