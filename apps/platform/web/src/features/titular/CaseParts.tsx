import { Badge, Card, EmptyState, Stack, Text } from "@hif/web/ui";

import type { Case } from "./data";
import { actorLabel, eventLabel, guardLabel, stateLabel } from "./labels";

type Move = Case["enabled"][number];
type Step = Case["history"][number];

/** What the titular may do now, each with the article of law that allows it. */
export function Moves({ moves }: { moves: Move[] }) {
  if (moves.length === 0) {
    return (
      <EmptyState
        title="Ahora no te toca actuar"
        description="El siguiente paso es del SEA o de otro actor."
      />
    );
  }
  return (
    <ul className="titular-list" aria-label="Lo que puedes hacer ahora">
      {moves.map((move) => (
        <li key={move.event}>
          <Card
            title={eventLabel(move.event)}
            description={`El caso pasa a: ${stateLabel(move.to_state)}`}
            actions={<Badge tone="brand">{move.legal_source}</Badge>}
          >
            {move.missing_guards.length > 0 && (
              <Text tone="muted" size="sm">
                Antes falta: {move.missing_guards.map(guardLabel).join(", ")}
              </Text>
            )}
          </Card>
        </li>
      ))}
    </ul>
  );
}

const when = (iso: string) =>
  new Date(iso).toLocaleDateString("es-CL", { day: "numeric", month: "short", year: "numeric" });

function StepLine({ step }: { step: Step }) {
  switch (step.kind) {
    case "rejection":
      return (
        <Text>
          Rechazado: {eventLabel(step.event ?? "")} ({actorLabel(step.actor ?? "")})
        </Text>
      );
    case "assumption":
      // Not a kernel step: where a replay starts, and why (its legal_source holds the reason).
      return <Text>{step.legal_source ?? `Punto de partida: ${stateLabel(step.from_state)}`}</Text>;
    default:
      return (
        <Text>
          {eventLabel(step.event ?? "")} · {actorLabel(step.actor ?? "")} →{" "}
          {stateLabel(step.to_state ?? step.from_state)}
        </Text>
      );
  }
}

/** The case's history in the order it happened, each step with its legal source. */
export function Timeline({ steps }: { steps: Step[] }) {
  if (steps.length === 0) {
    return <EmptyState title="El caso aún no tiene pasos registrados" />;
  }
  return (
    <ol className="titular-list" aria-label="Historia del caso">
      {[...steps]
        .sort((a, b) => a.seq - b.seq)
        .map((step) => (
          <li key={step.seq}>
            <Stack gap={1}>
              <StepLine step={step} />
              <Text tone="muted" size="sm">
                {[
                  when(step.occurred_at ?? step.recorded_at),
                  step.kind === "assumption" ? null : step.legal_source,
                ]
                  .filter(Boolean)
                  .join(" · ")}
              </Text>
            </Stack>
          </li>
        ))}
    </ol>
  );
}
