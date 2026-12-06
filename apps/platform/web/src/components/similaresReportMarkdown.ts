// Serializes the whole similares report to one markdown document, for the "copiar informe"
// button. Same sections, same order as the rendered report; a section with no data is omitted.
import type { Citation, SimilaresResult } from "@/api/client";
import { emptyMessage, observaciones, summarize, summaryLine } from "@/lib/similaresObservaciones";

import { citedSummary, outcomeShare } from "./citations";
import { inventoryLine, minedLine } from "./similaresLabels";

/** Still imported by the section components that render their own empty state. */
export const SIN_EVIDENCIA = "sin evidencia en el corpus";

/** The API's expediente coverage codes, as the report says them in Spanish. */
const COVERAGE_LABELS: Record<string, string> = {
  full: "completa",
  sin_expediente: "sin expediente",
  indice_descargado: "índice descargado",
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
  if (report.similars.length === 0) return [];
  const lines = [
    "| Expediente | Nombre | Titular · tipología · año | Puntaje | Razones | Cobertura |",
    "| --- | --- | --- | --- | --- | --- |",
  ];
  for (const similar of report.similars) {
    lines.push(
      `| ${similar.id_expediente} | ${similar.name ?? "—"} | ${inventoryLine(similar) ?? "—"} | ${String(similar.score)} | ${similar.reasons.join(", ")} | ${coverageLabel(similar.expediente_coverage)} |`
    );
  }
  return lines;
}

function expedientesSection(report: SimilaresResult): string[] {
  const lines: string[] = [];
  for (const similar of report.similars) {
    const expediente = similar.expediente;
    if (expediente === null) continue;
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
  return lines.length === 0 ? [] : lines.slice(0, -1);
}

function timelineSection(report: SimilaresResult): string[] {
  if (report.timeline.length === 0) return [];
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
      `- Días hasta la RCA: ${citedSummary(prediction.dias_hasta_rca, "días")} (citas: ${formatCitations(prediction.dias_hasta_rca.citations)})`
    );
  }
  if (prediction.icsara_rounds !== null) {
    lines.push(
      `- Rondas ICSARA: ${citedSummary(prediction.icsara_rounds)} (citas: ${formatCitations(prediction.icsara_rounds.citations)})`
    );
  }
  if (prediction.problemas_esperados.length > 0) {
    lines.push("- Problemas esperados:");
    for (const entry of prediction.problemas_esperados) {
      const kind = entry.kind ?? "sin tipo";
      lines.push(`  - ${entry.theme} / ${kind} (citas: ${formatCitations(entry.citations)})`);
    }
  }
  if (prediction.outcome_prevalence.length > 0) {
    const shares = prediction.outcome_prevalence
      .map(
        (p) =>
          `${outcomeShare(p.label_es, p.fraction)} (citas: ${p.citations.map((id) => `expediente ${id}`).join("; ")})`
      )
      .join(", ");
    lines.push(`- Resultados de los similares: ${shares}`);
  }
  if (lines.length === 0) return [];
  if (prediction.note !== "") lines.push(`- Nota: ${prediction.note}`);
  return lines;
}

function observacionesSection(report: SimilaresResult): string[] {
  if (report.similars.length === 0) return [];
  const lines = [summaryLine(summarize(report.similars))];
  for (const similar of report.similars) {
    lines.push("", `### ${similar.name ?? "Sin nombre"} (${similar.id_expediente})`);
    const found = observaciones(similar.documents);
    if (found.length === 0) lines.push(emptyMessage(similar));
    for (const doc of found) {
      const link = doc.url !== null ? ` — [Ver documento](${doc.url})` : "";
      lines.push(`- ${doc.date ?? "sin fecha"} · ${doc.kind}${link}`);
    }
  }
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
  lines.push(`- ${minedLine(report.similars)}`);
  return lines;
}

export function reportToMarkdown(report: SimilaresResult): string {
  const sections: [string, string[]][] = [
    ["Proyectos similares", similaresSection(report)],
    ["Historial de cada expediente", expedientesSection(report)],
    ["Línea de tiempo unificada", timelineSection(report)],
    ["Catálogo unificado de problemas", catalogSection(report)],
    ["Predicción", predictionSection(report)],
    ["Observaciones y rechazos de los similares", observacionesSection(report)],
    ["Cobertura del resultado", coverageSection(report)],
  ];
  const blocks = ["# Informe de proyectos similares"];
  let number = 0;
  for (const [title, lines] of sections) {
    if (lines.length === 0) continue;
    number += 1;
    blocks.push([`## ${String(number)}. ${title}`, ...lines].join("\n"));
  }
  return blocks.join("\n\n") + "\n";
}
