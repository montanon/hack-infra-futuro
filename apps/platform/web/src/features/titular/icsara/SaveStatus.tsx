import { Button, Stack, Text } from "@hif/web/ui";

import type { SaveState } from "./useServerAnswers";

interface Props {
  state: SaveState;
  onRetry: () => void;
}

/** Whether the typed answers reached the server, said quietly beside the count. */
export function SaveStatus({ state, onRetry }: Props) {
  if (state === "idle") return null;
  if (state === "error") {
    return (
      <Stack direction="row" gap={2} align="center" role="alert">
        <Text size="sm">No se pudo guardar.</Text>
        <Button size="sm" variant="ghost" onClick={onRetry}>
          Reintentar
        </Button>
      </Stack>
    );
  }
  if (state === "closed") {
    return (
      <Text size="sm" role="alert">
        Este ICSARA ya no recibe respuestas: el caso no está esperando la Adenda.
      </Text>
    );
  }
  if (state === "tooLong") {
    return (
      <Text size="sm" role="alert">
        Una respuesta es demasiado larga y no se guardó.
      </Text>
    );
  }
  return (
    <Text size="sm" tone="muted" aria-live="polite">
      {state === "saving" ? "Guardando…" : "Guardado"}
    </Text>
  );
}
