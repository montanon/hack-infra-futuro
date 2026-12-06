import { Button, EmptyState, Text, TextArea } from "@hif/web/ui";

import { MAX_ANSWER, type Answers } from "../draft";
import type { Observation } from "./rounds";

interface Props {
  /** This page's observations only: at most 25 answer boxes live at once. */
  observations: Observation[];
  answers: Answers;
  readOnly: boolean;
  /** Observations whose answer the server refused as too long. */
  tooLong?: ReadonlySet<number>;
  onAnswer: (observationId: number, text: string) => void;
  page: number;
  pages: number;
  onPage: (page: number) => void;
  /** The expediente on e-SEIA, where the ICSARA's official text is. */
  expedienteUrl?: string | null;
}

function chapterOf(o: Observation) {
  return o.chapter_title === null
    ? `Capítulo ${o.chapter_no}`
    : `Capítulo ${o.chapter_no} · ${o.chapter_title}`;
}

/** Where to read an observation whose text this deployment does not have (gap A). */
export function OfficialText({ url }: { url: string | null }) {
  const words = "Texto oficial: ver el ICSARA en el expediente";
  if (url === null) return <Text tone="muted">{words}</Text>;
  return (
    <a href={url} target="_blank" rel="noreferrer">
      {words}
    </a>
  );
}

/** A page of observations, each with the SEA's text and the titular's answer. */
export function ObservationList({
  observations,
  answers,
  readOnly,
  tooLong = new Set(),
  onAnswer,
  page,
  pages,
  onPage,
  expedienteUrl = null,
}: Props) {
  if (observations.length === 0) {
    return (
      <EmptyState
        title="Ninguna observación coincide"
        description="Prueba con otro capítulo, otro filtro u otra búsqueda."
      />
    );
  }
  return (
    <>
      <ol className="icsara__list" aria-label="Observaciones del ICSARA">
        {observations.map((o) => (
          <li key={o.id} className="icsara__item">
            {o.text === null ? (
              <>
                <p className="icsara__head">
                  <strong>
                    Observación N° {o.number} · {chapterOf(o)}
                  </strong>
                </p>
                <OfficialText url={expedienteUrl} />
              </>
            ) : (
              <>
                <p className="icsara__head">
                  <strong>Observación {o.number}</strong>
                  <span>{chapterOf(o)}</span>
                </p>
                <Text prose>{o.text}</Text>
              </>
            )}
            <TextArea
              label={`Tu respuesta a la observación ${o.number} (capítulo ${o.chapter_no})`}
              rows={3}
              readOnly={readOnly}
              maxLength={MAX_ANSWER}
              error={
                tooLong.has(o.id)
                  ? "La respuesta supera los 20.000 caracteres: acórtala para guardarla."
                  : undefined
              }
              value={answers[String(o.id)] ?? ""}
              onChange={(event) => {
                onAnswer(o.id, event.target.value);
              }}
            />
          </li>
        ))}
      </ol>
      <nav className="icsara__pager" aria-label="Páginas">
        <Button
          size="sm"
          variant="ghost"
          disabled={page <= 1}
          onClick={() => {
            onPage(page - 1);
          }}
        >
          Anterior
        </Button>
        <Text size="sm">
          Página {page} de {pages}
        </Text>
        <Button
          size="sm"
          variant="ghost"
          disabled={page >= pages}
          onClick={() => {
            onPage(page + 1);
          }}
        >
          Siguiente
        </Button>
      </nav>
    </>
  );
}
