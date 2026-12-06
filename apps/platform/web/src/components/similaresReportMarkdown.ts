// Serializes the whole similares report to one markdown document, for the "copiar informe"
// button. Same sections, same order, same "sin evidencia" declarations as the rendered report.
import type { Citation, SimilaresResult } from "@/api/client";

export const SIN_EVIDENCIA = "sin evidencia en el corpus";

/** The API's expediente coverage codes, as the report says them in Spanish. */
const COVERAGE_LABELS: Record<string, string> = {
  full: "completa",
  sin_expediente: "sin expediente",
};

export function coverageLabel(code: string): string {
  return COVERAGE_LABELS[code] ?? code;
}

function formatCitation(citation: Citation): string {
  const problem = citation.problem_id !== null ? `, problema ${citation.problem_id}` : "";
  return `expediente ${citation.expediente}, actuación ${String(citation.actuacion_row)}${problem}`;
}

function formatCitations(citations: Citation[]): string {
  return citations.map(formatCitation).join("; ");
}

function similaresSection(report: SimilaresResult): string[] {
  if (report.similars.length === 0) return [`_ ${SIN_EVIDENCIA}._`];
  const lines = ["| Expediente | Puntaje | Razones | Cobertura |", "| --- | --- | --- | --- |"];
  for (const similar of report.similars) {
    lines.push(
      `| ${similar.id_expediente} | ${String(similar.score)} | ${similar.reasons.join(", ")} | ${coverageLabel(similar.expediente_coverage)} |`
    );
  }
  return lines;
}

function expedientesSection(report: SimilaresResult): string[] {
  const lines: string[] = [];
  for (const similar of report.similars) {
    const expediente = similar.expediente;
    if (expediente === null) {
      lines.push(
        `### Expediente ${similar.id_expediente}`,
        "",
        `_ ${SIN_EVIDENCIA} (expediente no disponible)._`,
        ""
      );
      continue;
    }
    lines.push(`### Expediente ${expediente.id}`, "");
    lines.push("| # | Fecha | Documento | Emisor | Hito |", "| --- | --- | --- | --- | --- |");
    const ordered = [...expediente.actuaciones].sort((a, b) => a.row - b.row);
    for (const actuacion of ordered) {
      const emisor = actuacion.agency ?? actuacion.emisor_kind;
      lines.push(
        `| ${String(actuacion.row)} | ${actuacion.date ?? "sin fecha"} | ${actuacion.doc_type} | ${emisor} | ${actuacion.hito ?? "—"} |`
      );
    }
    lines.push("");
  }
  if (lines.length === 0) return [`_ ${SIN_EVIDENCIA}._`];
  return lines.slice(0, -1);
}

function timelineSection(report: SimilaresResult): string[] {
  if (report.timeline.length === 0) return [`_ ${SIN_EVIDENCIA}._`];
  const lines = [
    "| Hito | n | Mediana días desde presentación | Nota |",
    "| --- | --- | --- | --- |",
  ];
  for (const hito of report.timeline) {
    const mediana =
      hito.mediana_dias_desde_presentacion !== null
        ? String(hito.mediana_dias_desde_presentacion)
        : "sin mediana";
    lines.push(`| ${hito.hito} | ${String(hito.n)} | ${mediana} | ${hito.nota} |`);
    for (const hitoDate of hito.dates) {
      lines.push(`  - ${hitoDate.expediente}: ${hitoDate.date}`);
    }
  }
  return lines;
}

function catalogSection(report: SimilaresResult): string[] {
  if (report.catalog.length === 0) return [`_ ${SIN_EVIDENCIA}._`];
  const lines: string[] = [];
  for (const entry of report.catalog) {
    const kind = entry.kind ?? "sin tipo";
    lines.push(
      `- **${entry.theme} / ${kind}**: ${String(entry.n_problems)} problema(s) en ${String(entry.n_expedientes)} expediente(s). Citas: ${formatCitations(entry.citations)}`
    );
  }
  return lines;
}

function predictionSection(report: SimilaresResult): string[] {
  const prediction = report.prediction;
  const lines: string[] = [];
  if (prediction.dias_hasta_rca !== null) {
    lines.push(
      `- Días hasta la RCA: ${String(prediction.dias_hasta_rca.value)} (citas: ${formatCitations(prediction.dias_hasta_rca.citations)})`
    );
  } else {
    lines.push(`- Días hasta la RCA: ${SIN_EVIDENCIA}.`);
  }
  if (prediction.icsara_rounds !== null) {
    lines.push(
      `- Rondas ICSARA esperadas: ${String(prediction.icsara_rounds.value)} (citas: ${formatCitations(prediction.icsara_rounds.citations)})`
    );
  } else {
    lines.push(`- Rondas ICSARA esperadas: ${SIN_EVIDENCIA}.`);
  }
  if (prediction.problemas_esperados.length > 0) {
    lines.push("- Problemas esperados:");
    for (const entry of prediction.problemas_esperados) {
      const kind = entry.kind ?? "sin tipo";
      lines.push(`  - ${entry.theme} / ${kind} (citas: ${formatCitations(entry.citations)})`);
    }
  } else {
    lines.push(`- Problemas esperados: ${SIN_EVIDENCIA}.`);
  }
  if (prediction.outcome_prevalence.length > 0) {
    const shares = prediction.outcome_prevalence
      .map(
        (p) =>
          `${p.label}: ${String(Math.round(p.fraction * 100))}% (citas: ${p.citations.map((id) => `expediente ${id}`).join("; ")})`
      )
      .join(", ");
    lines.push(`- Resultados de los similares: ${shares}`);
  }
  if (prediction.note !== "") lines.push(`- Nota: ${prediction.note}`);
  return lines;
}

function coverageSection(report: SimilaresResult): string[] {
  const coverage = report.coverage;
  const lines = [
    `- Etapa de búsqueda: ${String(coverage.stage)}`,
    `- Criterios ampliados: ${coverage.widened.length > 0 ? coverage.widened.join(", ") : "ninguno"}`,
    `- Proyectos considerados: ${String(coverage.considered)}`,
    `- Similares sin expediente disponible: ${coverage.sin_expediente.length > 0 ? coverage.sin_expediente.join(", ") : "ninguno"}`,
    `- Similares sin problemas minados: ${coverage.sin_problemas.length > 0 ? coverage.sin_problemas.join(", ") : "ninguno"}`,
  ];
  if (coverage.nota !== "") lines.push(`- Nota: ${coverage.nota}`);
  return lines;
}

export function reportToMarkdown(report: SimilaresResult): string {
  const sections: [string, string[]][] = [
    ["## 1. Proyectos similares", similaresSection(report)],
    ["## 2. Historial de cada expediente", expedientesSection(report)],
    ["## 3. Línea de tiempo unificada", timelineSection(report)],
    ["## 4. Catálogo unificado de problemas", catalogSection(report)],
    ["## 5. Predicción", predictionSection(report)],
    ["## 6. Cobertura del resultado", coverageSection(report)],
  ];
  const blocks = ["# Informe de proyectos similares"];
  for (const [heading, lines] of sections) {
    blocks.push([heading, ...lines].join("\n"));
  }
  return blocks.join("\n\n") + "\n";
}
