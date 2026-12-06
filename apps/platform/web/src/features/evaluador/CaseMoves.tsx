import { Button, Card, EmptyState, Notice, Stack, Text } from "@hif/web/ui";

import { useTakeMove, type Move } from "./data";
import { eventLabel, stateLabel } from "./labels";
import type { EvaluatorActor } from "./role";

interface Props {
  caseId: number;
  actor: EvaluatorActor;
  moves: readonly Move[];
}

/**
 * The moves the kernel allows me now, each with the article of law behind it. Taking one posts it
 * to the kernel; a refusal shows the kernel's reason and source, and the case does not move.
 */
export function CaseMoves({ caseId, actor, moves }: Props) {
  const take = useTakeMove(caseId, actor);
  const outcome = take.data;
  return (
    <Card title="Qué puedes hacer ahora">
      <Stack gap={4}>
        {moves.length === 0 ? (
          <EmptyState title="El kernel no te permite ningún paso en esta etapa" />
        ) : (
          moves.map((move) => (
            <Stack key={move.event} gap={1}>
              <Stack direction="row" gap={3} align="center">
                <Button
                  variant="primary"
                  loading={take.isPending && take.variables === move.event}
                  disabled={take.isPending}
                  onClick={() => {
                    take.mutate(move.event);
                  }}
                >
                  {eventLabel(move.event)}
                </Button>
                <Text size="sm" tone="muted">
                  → {stateLabel(move.to_state)}
                </Text>
              </Stack>
              <Text size="sm">Fundamento: {move.legal_source}</Text>
              {move.missing_guards.length > 0 && (
                <Text size="sm" tone="muted">
                  Falta acreditar: {move.missing_guards.join(", ")}
                </Text>
              )}
            </Stack>
          ))
        )}
        {take.isError && (
          <Notice tone="danger" title="No se pudo enviar el paso">
            <p>Revisa tu conexión y vuelve a intentarlo: el reintento no repite el paso.</p>
          </Notice>
        )}
        {outcome?.ok === false && (
          <Notice tone="warning" title="El kernel rechazó el paso">
            <p>{outcome.rejected.reason}</p>
            <p>
              Fuente legal:{" "}
              {outcome.rejected.legal_source ?? "ninguna regla permite este paso aquí"}
            </p>
          </Notice>
        )}
        {outcome?.ok === true && (
          <Notice tone="success" title={`Paso registrado: ${stateLabel(outcome.case.state)}`} />
        )}
      </Stack>
    </Card>
  );
}
