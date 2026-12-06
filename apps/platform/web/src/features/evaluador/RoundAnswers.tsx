// The titular's answers to one ICSARA, as the evaluador reads them beside its observations
// (HIF-213). They show only once the Adenda answering that ICSARA was filed: before that they are
// a draft the titular is still writing.
import { Text } from "@hif/web/ui";

import type { RoundAnswers } from "./titularAnswers";

/** The line under the round's heading: the count, or why there is none. */
export function RoundAnswersNote({ answers, ids }: { answers: RoundAnswers; ids: number[] }) {
  switch (answers.kind) {
    case "notFiled":
      return <Text size="sm">El titular aún no presenta la Adenda de esta ronda.</Text>;
    case "failed":
      return (
        <Text size="sm" tone="muted">
          No se pudieron cargar las respuestas del titular.
        </Text>
      );
    case "loading":
      return (
        <Text size="sm" tone="muted">
          Cargando las respuestas del titular…
        </Text>
      );
    case "ready": {
      const answered = ids.filter((id) => answers.byObservation.has(id)).length;
      return <Text size="sm">{`${String(answered)} de ${String(ids.length)} respondidas`}</Text>;
    }
  }
}

const onDay = new Intl.DateTimeFormat("es-CL", {
  dateStyle: "long",
  timeZone: "America/Santiago",
});

/** Under one observation: the titular's answer with its date, or that there is none yet. */
export function ObservationAnswer({
  answers,
  observationId,
}: {
  answers: RoundAnswers;
  observationId: number;
}) {
  if (answers.kind !== "ready") return null;
  const answer = answers.byObservation.get(observationId);
  if (answer === undefined) {
    return (
      <Text size="sm" tone="muted">
        Sin respuesta aún
      </Text>
    );
  }
  return (
    <div>
      <Text size="sm">
        <strong>Respuesta del titular</strong> · {onDay.format(new Date(answer.updated_at))}
      </Text>
      <Text size="sm" prose>
        {answer.text}
      </Text>
    </div>
  );
}
