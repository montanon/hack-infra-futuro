// Shared rendering of a citation: expediente, actuación row, and the problem when mined.
import type { Citation } from "@/api/client";

export function formatCitation(citation: Citation): string {
  const problem = citation.problem_id !== null ? `, problema ${citation.problem_id}` : "";
  return `expediente ${citation.expediente}, actuación ${String(citation.actuacion_row)}${problem}`;
}
