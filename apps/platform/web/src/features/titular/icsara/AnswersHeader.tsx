import { Button, Notice, Stack, Text } from "@hif/web/ui";

import type { Icsara } from "../data";
import { SaveStatus } from "./SaveStatus";
import type { SaveState } from "./useServerAnswers";

const day = (iso: string) =>
  new Date(`${iso}T12:00:00`).toLocaleDateString("es-CL", {
    day: "numeric",
    month: "long",
    year: "numeric",
  });

interface Props {
  icsara: Icsara;
  answered: number;
  total: number;
  /** Whether the answers reached the server; "idle" until something is typed. */
  status: SaveState;
  onRetry: () => void;
}

/** The ICSARA's number and deadline, how many observations are answered, and the save status. */
export function AnswersHeader({ icsara, answered, total, status, onRetry }: Props) {
  return (
    <Stack gap={2}>
      <Stack direction="row" gap={4} align="center" className="icsara__wrap">
        <Text size="lg">ICSARA N° {icsara.sequence}</Text>
        {icsara.answer_due_on && (
          <Text tone="muted">Adenda vence el {day(icsara.answer_due_on)}</Text>
        )}
      </Stack>
      <progress
        className="icsara__progress"
        value={answered}
        max={Math.max(1, total)}
        aria-label="Observaciones respondidas"
      />
      <Stack direction="row" gap={4} align="center" className="icsara__wrap">
        <Text aria-live="polite">
          Respondiste {answered} de {total}
        </Text>
        <SaveStatus state={status} onRetry={onRetry} />
      </Stack>
    </Stack>
  );
}

/** The saved answers could not be read: the browser's copy shows, read only, until a retry. */
export function LoadFailed({ failed, onRetry }: { failed: boolean; onRetry: () => void }) {
  if (!failed) return null;
  return (
    <Notice tone="danger" title="No se pudieron cargar tus respuestas">
      <p>
        Ves lo que este navegador guardó. Para no pisar lo que ya guardaste, las respuestas quedan
        en solo lectura hasta que se carguen.
      </p>
      <Button size="sm" variant="secondary" onClick={onRetry}>
        Reintentar
      </Button>
    </Notice>
  );
}
