import { QueryView } from "@hif/web/query";
import { Badge, Card, EmptyState, Grid, Skeleton, Stack, Stat, Tabs, Text } from "@hif/web/ui";
import type { ReactNode } from "react";

import { CaseTimeline } from "./CaseTimeline";
import {
  isSimulation,
  useCase,
  useCaseDocuments,
  useCaseIcsaras,
  useCaseParticipation,
  useExpedienteUrl,
  type Case,
  type CaseActor,
  type TimelineEntry,
} from "./data";
import { DecisionPanel } from "./DecisionPanel";
import { IcsaraObservations } from "./IcsaraObservations";
import { actorLabel, eventLabel, stateLabel } from "./labels";

interface Props {
  caseId: number;
  actor: CaseActor;
  /** Extra controls beside the state badge, e.g. following the case (the app passes them). */
  actions?: ReactNode;
}

/** One case in a column of Vista por actor: where it is, what I may do now and with which article, and what happened. */
export function CaseView({ caseId, actor, actions }: Props) {
  const query = useCase(caseId, actor);
  return (
    <QueryView query={query} errorTitle={`No se pudo cargar el caso ${String(caseId)}`}>
      {(c) => (
        <Stack gap={6}>
          <Card
            title={`Caso ${String(c.id)}`}
            actions={
              <Stack direction="row" gap={2}>
                {isSimulation(c) && <Badge tone="warning">simulación</Badge>}
                {actions}
                <Badge tone="brand" dot>
                  {stateLabel(c.state)}
                </Badge>
              </Stack>
            }
          >
            <Grid>
              <Stat label="Etapa actual" value={stateLabel(c.state)} />
              <Stat label="Pasos registrados" value={String(c.history.length)} />
              <Stat label="Antecedentes acreditados" value={String(c.facts.length)} />
            </Grid>
          </Card>
          <DecisionPanel current={c} actor={actor} />
          <CaseTimeline entries={c.history} />
        </Stack>
      )}
    </QueryView>
  );
}

/** What a step means in the evaluador's words; a refused one says so. */
function describeStep(row: Pick<TimelineEntry, "kind" | "event">): string {
  const name = eventLabel(row.event ?? "");
  return row.kind === "rejection" ? `Rechazado: ${name}` : name;
}

/** The history slot's parts: app/case's CaseTimeline takes them as they are. */
export interface TimelineParts {
  history: Case["history"];
  describe: (row: TimelineEntry) => string;
  actorLabel: (actor: string) => string;
}

interface TabsProps {
  /** The case as the frame loaded it: its history and mode. */
  caseData: Case;
  actor: CaseActor;
  /** The history, drawn by app/case's CaseTimeline (passed in by app/wiring). */
  timeline: (parts: TimelineParts) => ReactNode;
  /** Shown under the moves in "Ahora te toca" (app/ composes it in). */
  nowExtra?: ReactNode;
}

/** The evaluador's case page, inside the shared frame: Ahora te toca · Observaciones · Historia · Documentos. */
export function CaseTabs({ caseData, actor, timeline, nowExtra }: TabsProps) {
  return (
    <Tabs
      label="Secciones del caso"
      tabs={[
        {
          id: "ahora",
          label: "Ahora te toca",
          content: (
            <>
              <NowTab caseId={caseData.id} actor={actor} />
              {nowExtra}
            </>
          ),
        },
        {
          id: "observaciones",
          label: "Observaciones",
          content: <ObservationsTab caseData={caseData} />,
        },
        {
          id: "historia",
          label: "Historia",
          content: timeline({ history: caseData.history, describe: describeStep, actorLabel }),
        },
        { id: "documentos", label: "Documentos", content: <DocumentsTab caseId={caseData.id} /> },
      ]}
    />
  );
}

/** The moves, read as this actor (the frame's copy of the case may be another role's). */
function NowTab({ caseId, actor }: { caseId: number; actor: CaseActor }) {
  const query = useCase(caseId, actor);
  return (
    <QueryView
      query={query}
      loading={<Skeleton label="Cargando lo que te toca" />}
      errorTitle="No se pudo cargar lo que te toca"
    >
      {(c) => <DecisionPanel current={c} actor={actor} />}
    </QueryView>
  );
}

function ObservationsTab({ caseData }: { caseData: Case }) {
  const icsaras = useCaseIcsaras(caseData.id);
  const participation = useCaseParticipation(caseData.id);
  const url = useExpedienteUrl(participation.data?.project_id ?? null);
  return (
    <QueryView
      query={icsaras}
      loading={<Skeleton label="Cargando las observaciones" />}
      errorTitle="No se pudieron cargar las observaciones"
    >
      {(list) => (
        <IcsaraObservations
          simulation={isSimulation(caseData)}
          history={caseData.history}
          icsaras={list}
          windows={participation.data?.windows ?? []}
          expedienteUrl={url.data ?? null}
          {...(caseData.mode === "replay" ? {} : { caseId: caseData.id })}
        />
      )}
    </QueryView>
  );
}

const uploaded = new Intl.DateTimeFormat("es-CL", { dateStyle: "medium" });

function DocumentsTab({ caseId }: { caseId: number }) {
  const documents = useCaseDocuments(caseId);
  return (
    <Card title="Documentos del caso">
      <QueryView
        query={documents}
        loading={<Skeleton label="Cargando los documentos" />}
        errorTitle="No se pudieron cargar los documentos"
      >
        {(list) =>
          list.length === 0 ? (
            <EmptyState title="Este caso aún no tiene documentos subidos" />
          ) : (
            <ul aria-label="Documentos del caso">
              {list.map((d) => (
                <li key={d.id}>
                  <Text size="sm">
                    {d.name} · {uploaded.format(new Date(d.uploaded_at))}
                    {d.page_count === null ? "" : ` · ${String(d.page_count)} páginas`}
                  </Text>
                </li>
              ))}
            </ul>
          )
        }
      </QueryView>
    </Card>
  );
}
