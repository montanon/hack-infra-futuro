import { QueryView } from "@hif/web/query";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  Eyebrow,
  Heading,
  Notice,
  Skeleton,
  Stack,
  Stat,
  Text,
} from "@hif/web/ui";

import { useCase, useParticipation, type CaseEvent, type CaseParticipation } from "./data";
import { Participation } from "./Participation";
import { nextDeadline } from "./deadlines";
import { ACTOR, eventLabel, moment, PHASE_LABEL, STAGE, stageLabel } from "./words";

/** One case for a neighbour: where it stands, what comes next, what happened, and how to take part. */
export function CasePage({ caseId, onBack }: { caseId: number; onBack: () => void }) {
  const kase = useCase(caseId);
  const participation = useParticipation(caseId);
  const project = participation.data;

  return (
    <Stack gap={8}>
      <Stack gap={2}>
        <div>
          <Button variant="ghost" size="sm" onClick={onBack}>
            ← Volver
          </Button>
        </div>
        <Eyebrow>Proyecto</Eyebrow>
        <Heading level={1}>{project?.project_name ?? `Caso ${String(caseId)}`}</Heading>
        {project?.expediente_name !== undefined &&
          project.expediente_name !== null &&
          project.expediente_name !== project.project_name && (
            <Text tone="muted">{project.expediente_name}</Text>
          )}
      </Stack>

      <QueryView query={kase} errorTitle="No se pudo cargar el estado del proyecto">
        {(c) => (
          <Stack gap={8}>
            <Card
              title="¿En qué etapa está?"
              actions={
                <Stack direction="row" gap={2}>
                  {c.mode === "simulation" && <Badge tone="warning">Simulación</Badge>}
                  <Badge tone="brand">{PHASE_LABEL[STAGE[c.state].phase]}</Badge>
                </Stack>
              }
            >
              <Stack gap={4}>
                <Heading level={2} size="lg">
                  {STAGE[c.state].label}
                </Heading>
                <NextDeadline participation={participation.data} />
                <Follow />
              </Stack>
            </Card>
            <section aria-labelledby="vecino-timeline">
              <Stack gap={4}>
                <Heading level={2} id="vecino-timeline">
                  Lo que ha pasado
                </Heading>
                <Timeline events={c.history} />
              </Stack>
            </section>
          </Stack>
        )}
      </QueryView>

      <section aria-labelledby="vecino-participation">
        <Stack gap={4}>
          <Heading level={2} id="vecino-participation">
            Participa
          </Heading>
          <QueryView
            query={participation}
            loading={<Skeleton lines={3} />}
            isEmpty={(p) => p.windows.length === 0}
            empty={
              <EmptyState
                title="Este proyecto no tiene procesos de participación registrados"
                description="Si el SEA abre uno, aparecerá aquí con sus fechas."
              />
            }
            errorTitle="No se pudo cargar la participación ciudadana"
          >
            {(p) => <Participation caseId={caseId} windows={p.windows} />}
          </QueryView>
        </Stack>
      </section>
    </Stack>
  );
}

function NextDeadline({ participation }: { participation: CaseParticipation | undefined }) {
  if (participation === undefined) return null;
  const next = nextDeadline(participation.windows);
  return (
    <Stat label="Próximo plazo" value={next ?? "No hay plazos para la ciudadanía por ahora"} />
  );
}

function Follow() {
  return (
    <Stack direction="row" gap={3} align="center">
      <Button disabled aria-describedby="vecino-follow-soon">
        Seguir este proyecto
      </Button>
      <span id="vecino-follow-soon">
        <Badge tone="info">Pronto: te avisaremos cuando cambie de etapa</Badge>
      </span>
    </Stack>
  );
}

function describe(event: CaseEvent): string {
  switch (event.kind) {
    case "step":
      // By the event, not the target state: a step that stays in its state (closing a
      // participation round) would otherwise read as a repeat of the row before it.
      return (
        (event.event === null ? null : eventLabel(event.event)) ??
        (event.to_state === null ? "Avanzó de etapa" : stageLabel(event.to_state))
      );
    case "rejection":
      return "Se intentó un paso que la ley no permite en esta etapa";
    default:
      return `El registro empieza en: ${stageLabel(event.from_state)}`;
  }
}

function Timeline({ events }: { events: CaseEvent[] }) {
  if (events.length === 0) {
    return (
      <EmptyState
        title="Aún no hay pasos registrados"
        description="Cuando el proyecto avance, cada paso aparecerá aquí con la norma que lo permite."
      />
    );
  }
  return (
    <Stack gap={4} role="list" aria-label="Historia del proyecto">
      {events.map((e) => (
        <div role="listitem" key={e.seq}>
          <Stack gap={1}>
            {e.occurred_at !== null && (
              <Text tone="muted" size="sm">
                {moment(e.occurred_at)}
              </Text>
            )}
            <Text>{describe(e)}</Text>
            <Text tone="muted" size="sm">
              {[e.actor === null ? null : (ACTOR[e.actor] ?? e.actor), e.legal_source]
                .filter((part) => part !== null)
                .join(" · ")}
            </Text>
            {e.kind === "rejection" && <Notice tone="info" title="Este paso no cambió la etapa" />}
          </Stack>
        </div>
      ))}
    </Stack>
  );
}
