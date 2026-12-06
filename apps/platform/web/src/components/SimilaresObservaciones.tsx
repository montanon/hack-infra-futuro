import type { Similar } from "@/api/client";
import {
  downloadingLine,
  emptyMessage,
  observaciones,
  summarize,
  summaryLine,
} from "@/lib/similaresObservaciones";
import { CATEGORY_LABEL } from "@/lib/timelineCategories";

interface Props {
  similars: Similar[];
}

/**
 * What each similar project was observed or rejected for, from its e-SEIA documents (HIF-243).
 * The badge reuses the timeline's category tokens (`data-category`, HIF-234).
 */
export function SimilaresObservaciones({ similars }: Props) {
  const downloading = downloadingLine(similars);
  return (
    <div>
      <p>
        <strong>{summaryLine(summarize(similars))}</strong>
      </p>
      {downloading !== null && <p role="status">{downloading}</p>}
      {similars.map((similar) => {
        const found = observaciones(similar.documents);
        return (
          <div key={similar.id_expediente} data-testid={`observaciones-${similar.id_expediente}`}>
            <h5>
              {similar.name ?? "Sin nombre"} ({similar.id_expediente})
            </h5>
            {found.length === 0 ? (
              <p>{emptyMessage(similar)}</p>
            ) : (
              <ul>
                {found.map((doc, index) => (
                  <li key={`${doc.kind}/${doc.date ?? ""}/${String(index)}`}>
                    <span className="expediente-timeline__badge" data-category="observaciones">
                      {CATEGORY_LABEL.observaciones}
                    </span>{" "}
                    {doc.date ?? "sin fecha"} · {doc.kind}
                    {doc.url !== null && (
                      <>
                        {" "}
                        <a href={doc.url} target="_blank" rel="noreferrer">
                          Ver documento
                        </a>
                      </>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </div>
        );
      })}
    </div>
  );
}
