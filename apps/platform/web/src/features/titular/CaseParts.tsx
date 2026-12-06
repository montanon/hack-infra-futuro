import { Badge, Button, Card, EmptyState, Notice, Stack, Text } from "@hif/web/ui";
import { useState } from "react";

import { useTakeMove, type Case } from "./data";
import { actorLabel, eventLabel, guardLabel, stateLabel } from "./labels";

type Move = Case["enabled"][number];
type Step = Case["history"][number];

type Take = ReturnType<typeof useTakeMove>;

/** The Adenda is filed with its PDF in its own tab; every other move the titular takes here. */
const FILED_ELSEWHERE: Partial<Record<Move["event"], string>> = {
  file_adenda: "Se presenta en «Preguntas del SEA (ICSARA)», con su PDF.",
};

/** Moves that end the case for good: the titular confirms them before the kernel is asked. */
const FINAL: Partial<Record<Move["event"], string>> = {
  withdraw: "El proyecto saldrá de la evaluación y no podrás retomarlo.",
};

function MoveActions({ move, take }: { move: Move; take: Take | undefined }) {
  const [confirming, setConfirming] = useState(false);
  const source = <Badge tone="brand">{move.legal_source}</Badge>;
  if (take === undefined || FILED_ELSEWHERE[move.event] !== undefined) return source;
  const label = eventLabel(move.event);
  const fire = () => {
    setConfirming(false);
    take.mutate(move.event);
  };
  const warning = FINAL[move.event];
  if (warning !== undefined && confirming) {
    return (
      <Stack direction="row" gap={2} align="center">
        <Text size="sm">{warning} ¿Confirmas?</Text>
        <Button variant="danger" size="sm" onClick={fire}>
          Sí, {label.toLowerCase()}
        </Button>
        <Button
          variant="ghost"
          size="sm"
          onClick={() => {
            setConfirming(false);
          }}
        >
          Cancelar
        </Button>
      </Stack>
    );
  }
  return (
    <Stack direction="row" gap={2} align="center">
      {source}
      <Button
        variant={warning === undefined ? "primary" : "danger"}
        size="sm"
        loading={take.isPending && take.variables === move.event}
        disabled={take.isPending}
        onClick={() => {
          if (warning === undefined) fire();
          else setConfirming(true);
        }}
      >
        {label}
      </Button>
    </Stack>
  );
}

function MoveList({
  moves,
  label,
  take,
}: {
  moves: Move[];
  label: string;
  take: Take | undefined;
}) {
  return (
    <ul className="titular-list" aria-label={label}>
      {moves.map((move) => (
        <li key={move.event}>
          <Card
            title={eventLabel(move.event)}
            description={`El caso pasa a: ${stateLabel(move.to_state)}`}
            actions={<MoveActions move={move} take={take} />}
          >
            {move.missing_guards.length > 0 && (
              <Text tone="muted" size="sm">
                Antes falta: {move.missing_guards.map(guardLabel).join(", ")}
              </Text>
            )}
            {take !== undefined && FILED_ELSEWHERE[move.event] !== undefined && (
              <Text tone="muted" size="sm">
                {FILED_ELSEWHERE[move.event]}
              </Text>
            )}
          </Card>
        </li>
      ))}
    </ul>
  );
}

function TakeResult({ take }: { take: Take }) {
  if (take.status === "error") {
    return (
      <Notice tone="danger" title="No se pudo registrar el paso">
        <p>Puedes reintentar: no se registrará dos veces.</p>
      </Notice>
    );
  }
  if (take.status !== "success") return null;
  const outcome = take.data;
  if (!outcome.ok) {
    return (
      <Notice tone="danger" title="El procedimiento no permite este paso">
        <p>{outcome.rejected.reason}</p>
        {outcome.rejected.legal_source && <p>Fuente: {outcome.rejected.legal_source}</p>}
      </Notice>
    );
  }
  return <Notice tone="success" title={`Paso registrado: ${stateLabel(outcome.case.state)}`} />;
}

/**
 * What the titular may do now, each with the article of law that allows it. Moves that still wait
 * on a condition (a reposición before there is anything to appeal) fold under "Más adelante".
 */
export function Moves({ caseId, moves }: { caseId: number; moves: Move[] }) {
  const take = useTakeMove(caseId);
  const now = moves.filter((m) => m.missing_guards.length === 0);
  const later = moves.filter((m) => m.missing_guards.length > 0);
  return (
    <Stack gap={4}>
      {now.length === 0 ? (
        <EmptyState
          title="Ahora no te toca actuar"
          description="El siguiente paso es del SEA o de otro actor."
        />
      ) : (
        <MoveList moves={now} label="Lo que puedes hacer ahora" take={take} />
      )}
      <TakeResult take={take} />
      {later.length > 0 && (
        <details className="titular-later">
          <summary>Más adelante ({later.length})</summary>
          <MoveList moves={later} label="Más adelante" take={undefined} />
        </details>
      )}
    </Stack>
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
