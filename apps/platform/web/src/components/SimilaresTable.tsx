import type { Similar } from "@/api/client";

import { SIN_EVIDENCIA, coverageLabel } from "./similaresReportMarkdown";

interface Props {
  similars: Similar[];
}

/** Section 1: the similar projects, with the score and the reasons behind it. */
export function SimilaresTable({ similars }: Props) {
  if (similars.length === 0) {
    return <p>{SIN_EVIDENCIA}.</p>;
  }
  return (
    <table>
      <thead>
        <tr>
          <th>Expediente</th>
          <th>Puntaje</th>
          <th>Razones</th>
          <th>Cobertura</th>
        </tr>
      </thead>
      <tbody>
        {similars.map((similar) => (
          <tr key={similar.id_expediente}>
            <td>{similar.id_expediente}</td>
            <td>{similar.score}</td>
            <td>{similar.reasons.join(", ")}</td>
            <td>{coverageLabel(similar.expediente_coverage)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
