// Shared rendering of a citation and of the prediction's numbers (HIF-239).
import type { Citation, CitedNumber } from "@/api/client";

const SOURCE_LABELS: Record<string, string> = {
  expediente: "expedientes minados",
  inventario: "inventario",
  documentos: "documentos descargados",
};

/** A citation: the expediente and, for a mined pack, the actuación row and problem. */
export function formatCitation(citation: Citation): string {
  if (citation.actuacion_row === null) {
    const source = SOURCE_LABELS[citation.source] ?? citation.source;
    return `expediente ${citation.expediente} (${source})`;
  }
  const problem = citation.problem_id !== null ? `, problema ${citation.problem_id}` : "";
  return `expediente ${citation.expediente}, actuación ${String(citation.actuacion_row)}${problem}`;
}

/** "mediana 200 días (fuente: inventario, 3 proyectos)"; the unit is optional. */
export function citedSummary(cited: CitedNumber, unit = ""): string {
  const source = SOURCE_LABELS[cited.source] ?? cited.source;
  const n = cited.citations.length;
  const projects = n === 1 ? "proyecto" : "proyectos";
  const suffix = unit === "" ? "" : ` ${unit}`;
  return `mediana ${String(cited.value)}${suffix} (fuente: ${source}, ${String(n)} ${projects})`;
}

/** "Aprobado 67 %": the Spanish label of the outcome, never the machine key. */
export function outcomeShare(label: string, fraction: number): string {
  return `${label} ${String(Math.round(fraction * 100))} %`;
}
