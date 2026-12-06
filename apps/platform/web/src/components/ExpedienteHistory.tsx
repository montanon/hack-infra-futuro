import type { Expediente, Similar } from "@/api/client";

import { SIN_EVIDENCIA } from "./similaresReportMarkdown";

function ExpedienteTable({ expediente }: { expediente: Expediente }) {
  // Ordered in time: the artifact rows are chronological, so sort by row, never by date
  // strings (some actuaciones have no date).
  const ordered = [...expediente.actuaciones].sort((a, b) => a.row - b.row);
  return (
    <table>
      <thead>
        <tr>
          <th>#</th>
          <th>Fecha</th>
          <th>Documento</th>
          <th>Emisor</th>
          <th>Hito</th>
        </tr>
      </thead>
      <tbody>
        {ordered.map((actuacion) => (
          <tr key={actuacion.row}>
            <td>{actuacion.row}</td>
            <td>{actuacion.date ?? "sin fecha"}</td>
            <td>{actuacion.doc_type}</td>
            <td>{actuacion.agency ?? actuacion.emisor_kind}</td>
            <td>{actuacion.hito ?? "—"}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

interface Props {
  similars: Similar[];
}

/** Section 2: the per-similar expediente history. A similar whose expediente is not
 *  available is declared as such, never silently skipped. */
export function ExpedienteHistory({ similars }: Props) {
  if (similars.length === 0) {
    return <p>{SIN_EVIDENCIA}.</p>;
  }
  return (
    <>
      {similars.map((similar) => (
        <section key={similar.id_expediente} aria-label={`Expediente ${similar.id_expediente}`}>
          <h5>Expediente {similar.id_expediente}</h5>
          {similar.expediente === null ? (
            <p>
              {SIN_EVIDENCIA} (expediente no disponible).
            </p>
          ) : (
            <ExpedienteTable expediente={similar.expediente} />
          )}
        </section>
      ))}
    </>
  );
}
