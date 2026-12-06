import type { CatalogEntry } from "@/api/client";

import { formatCitation } from "./citations";
import { SIN_EVIDENCIA } from "./similaresReportMarkdown";

function CatalogRow({ entry }: { entry: CatalogEntry }) {
  return (
    <tr>
      <td>{entry.theme}</td>
      <td>{entry.kind ?? "sin tipo"}</td>
      <td>{entry.n_expedientes}</td>
      <td>{entry.n_problems}</td>
      <td>
        <ul>
          {entry.citations.map((citation, index) => (
            <li key={index}>{formatCitation(citation)}</li>
          ))}
        </ul>
      </td>
    </tr>
  );
}

interface Props {
  catalog: CatalogEntry[];
}

/** Section 4: the unified problem catalog, one row per theme+kind, every claim cited. */
export function ProblemCatalog({ catalog }: Props) {
  if (catalog.length === 0) {
    return <p>{SIN_EVIDENCIA}.</p>;
  }
  return (
    <table>
      <thead>
        <tr>
          <th>Tema</th>
          <th>Tipo</th>
          <th>Expedientes</th>
          <th>Problemas</th>
          <th>Citas</th>
        </tr>
      </thead>
      <tbody>
        {catalog.map((entry) => (
          <CatalogRow key={`${entry.theme}/${entry.kind ?? ""}`} entry={entry} />
        ))}
      </tbody>
    </table>
  );
}
