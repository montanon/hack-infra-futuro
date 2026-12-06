import type { UnifiedHito } from "@/api/client";

import { SIN_EVIDENCIA } from "./similaresReportMarkdown";

interface Props {
  timeline: UnifiedHito[];
}

/** Section 3: the unified timeline, one row per hito, with the median calendar days. */
export function UnifiedTimeline({ timeline }: Props) {
  if (timeline.length === 0) {
    return <p>{SIN_EVIDENCIA}.</p>;
  }
  return (
    <table>
      <thead>
        <tr>
          <th>Hito</th>
          <th>n</th>
          <th>Mediana días desde presentación</th>
          <th>Fechas</th>
          <th>Nota</th>
        </tr>
      </thead>
      <tbody>
        {timeline.map((hito) => (
          <tr key={hito.hito}>
            <td>{hito.hito}</td>
            <td>{hito.n}</td>
            <td>{hito.mediana_dias_desde_presentacion ?? "sin mediana"}</td>
            <td>{hito.dates.map((d) => `${d.expediente}: ${d.date}`).join("; ")}</td>
            <td>{hito.nota}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
