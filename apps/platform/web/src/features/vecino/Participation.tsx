import { Badge, Button, Card, Notice, Stack, Text, TextArea } from "@hif/web/ui";
import { useState, type SyntheticEvent } from "react";

import {
  isWindowKind,
  newObservationKey,
  takesObservations,
  useSubmitObservation,
  type ParticipationWindow,
} from "./data";
import { windowDates } from "./deadlines";
import { WINDOW_KIND, WINDOW_STATUS } from "./words";

const MIN = 10;
const MAX = 5000;

const kindLabel = (kind: string) => (isWindowKind(kind) ? WINDOW_KIND[kind] : kind);

const observationsText = (n: number) =>
  n === 1 ? "1 observación enviada" : `${String(n)} observaciones enviadas`;

/** The case's participation windows; an open one takes an observation. */
export function Participation({
  caseId,
  windows,
}: {
  caseId: number;
  windows: ParticipationWindow[];
}) {
  const open = windows.filter((w) => w.status === "open" && takesObservations(w.kind));
  // A window that refused an observation keeps its form (and the draft) after the reload shows it
  // closed, so the citizen sees why and does not lose what they wrote.
  const [refused, setRefused] = useState<number | null>(null);
  return (
    <Stack gap={4}>
      {open.length === 0 && (
        <Notice tone="info" title="Ahora no hay un plazo abierto para enviar observaciones">
          <p>Aquí verás cuándo abre la próxima etapa de participación ciudadana.</p>
        </Notice>
      )}
      {windows.map((w) => (
        <Card
          key={w.id}
          title={`${kindLabel(w.kind)}${w.round === null ? "" : ` · ronda ${String(w.round)}`}`}
          description={windowDates(w)}
          actions={
            <Badge tone={WINDOW_STATUS[w.status].tone} dot={w.status === "open" ? "pulse" : false}>
              {WINDOW_STATUS[w.status].label}
            </Badge>
          }
        >
          <Stack gap={3}>
            <Text tone="muted" size="sm">
              {observationsText(w.observations)}
            </Text>
            {w.status === "open" && !takesObservations(w.kind) && (
              <Text tone="muted" size="sm">
                Este proceso es con comunidades indígenas, por medio de sus instituciones: no recibe
                observaciones del público.
              </Text>
            )}
            {takesObservations(w.kind) && (w.status === "open" || refused === w.id) && (
              <ObservationForm
                caseId={caseId}
                window={w}
                onRefused={() => {
                  setRefused(w.id);
                }}
              />
            )}
          </Stack>
        </Card>
      ))}
    </Stack>
  );
}

function ObservationForm({
  caseId,
  window: w,
  onRefused,
}: {
  caseId: number;
  window: ParticipationWindow;
  onRefused: () => void;
}) {
  const [text, setText] = useState("");
  const [sent, setSent] = useState(false);
  // One key per draft: resending the same text after a failure cannot file it twice.
  const [draft, setDraft] = useState(() => ({ key: newObservationKey(), text: "" }));
  const [tooShort, setTooShort] = useState(false);
  const submit = useSubmitObservation(caseId);

  const onSubmit = (event: SyntheticEvent<HTMLFormElement>) => {
    event.preventDefault();
    const trimmed = text.trim();
    if (trimmed.length < MIN) {
      setTooShort(true);
      return;
    }
    setTooShort(false);
    setSent(false);
    const key = trimmed === draft.text ? draft.key : newObservationKey();
    setDraft({ key, text: trimmed });
    submit.mutate(
      { processId: w.id, text: trimmed, key },
      {
        onSuccess: (result) => {
          if (result.ok) {
            setText("");
            setSent(true);
            setDraft({ key: newObservationKey(), text: "" });
          } else {
            onRefused();
          }
        },
      }
    );
  };

  return (
    <form onSubmit={onSubmit} aria-label={`Observación para ${kindLabel(w.kind)}`}>
      <Stack gap={3}>
        <TextArea
          label="Tu observación"
          hint="Cuéntale al SEA qué te preocupa o qué debería considerar del proyecto. No incluyas datos personales de otras personas."
          value={text}
          maxLength={MAX}
          onChange={(e) => {
            setText(e.target.value);
            setSent(false);
          }}
          {...(tooShort ? { error: `Escribe al menos ${String(MIN)} caracteres.` } : {})}
        />
        {sent && (
          <Notice tone="success" title="Recibimos tu observación">
            <p>Quedó registrada en este proceso de participación.</p>
          </Notice>
        )}
        {submit.data?.ok === false && (
          <Notice tone="warning" title="El plazo ya no está abierto">
            <p>Este proceso cerró o aún no abre, así que no se pudo enviar tu observación.</p>
          </Notice>
        )}
        {submit.isError && (
          <Notice tone="danger" title="No se pudo enviar tu observación">
            <p>{submit.error.message}</p>
          </Notice>
        )}
        <div>
          <Button
            type="submit"
            variant="primary"
            loading={submit.isPending}
            disabled={w.status !== "open"}
          >
            Enviar observación
          </Button>
        </div>
      </Stack>
    </form>
  );
}
