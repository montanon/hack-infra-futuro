import { useCallback, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";

import { QueryView } from "@hif/web/query";
import { Button, EmptyState, Heading, Notice, Skeleton, Stack, Tabs, Text } from "@hif/web/ui";

import { useCase, useParticipation, useProject, type Case, type CaseEvent } from "./data";
import { Participation } from "./Participation";
import { ClosedParticipation, Resumen } from "./Resumen";
import { actorLabel, describeStep, expedienteOf, instrumentOf, participationNow } from "./summary";
import { moment } from "./words";

/** The page around the vecino's tabs: the app's shared case frame (header, ribbon, rail). */
export type CaseFrameSlot = (args: {
  caseId: number;
  onBack: () => void;
  /**
   * Always false: Resumen already says what the project is and where it passes, so the frame's rail
   * keeps only the next deadline and "Ver fuente" (CaseFrame's prop of the same name).
   */
  projectInRail: false;
  children: (caseData: Case) => ReactNode;
}) => ReactNode;

/** The case's history in the vecino's words, drawn by the app's shared timeline. */
export type TimelineSlot = (history: Case["history"]) => ReactNode;

/** One case for a neighbour, in the app's frame: Resumen · Participa · Historia. */
export function CasePage({
  caseId,
  onBack,
  frame = PlainFrame,
  timeline,
}: {
  caseId: number;
  onBack: () => void;
  frame?: CaseFrameSlot | undefined;
  timeline?: TimelineSlot | undefined;
}) {
  return frame({
    caseId,
    onBack,
    projectInRail: false,
    children: (c) => <CaseTabs caseData={c} timeline={timeline} />,
  });
}

function CaseTabs({ caseData, timeline }: { caseData: Case; timeline: TimelineSlot | undefined }) {
  const [tab, setTab] = useState("resumen");
  const participation = useParticipation(caseData.id);
  const project = useProject(participation.data?.project_id ?? null);
  const expedienteName = participation.data?.expediente_name ?? null;
  const windows = participation.data?.windows ?? [];
  const instrument = instrumentOf(caseData, expedienteOf(project.data, expedienteName));
  const now = participationNow(windows);
  const [participaHost] = useState(() => document.createElement("div"));

  const participa = (
    <QueryView
      query={participation}
      loading={<Skeleton lines={3} />}
      errorTitle="No se pudo cargar la participación ciudadana"
    >
      {(p) =>
        caseData.mode === "replay" ? (
          <Notice
            tone="info"
            title="Este es el expediente real tal como ocurrió. Puedes leerlo completo; no recibe observaciones aquí."
          />
        ) : p.windows.length === 0 ? (
          <EmptyState
            title="Este proyecto no tiene participación ciudadana registrada"
            description="Si el SEA abre una, aparecerá aquí con sus fechas."
          />
        ) : (
          <Stack gap={4}>
            {now.kind === "closed" && <ClosedParticipation now={now} />}
            <Participation
              caseId={caseData.id}
              windows={p.windows}
              instrument={instrument}
              mode={caseData.mode}
            />
          </Stack>
        )
      }
    </QueryView>
  );

  return (
    <>
      {createPortal(participa, participaHost)}
      <Tabs
        label="Secciones del proyecto"
        value={tab}
        onChange={setTab}
        tabs={[
          {
            id: "resumen",
            label: "Resumen",
            content: (
              <Resumen
                caseData={caseData}
                project={project.data}
                expedienteName={expedienteName}
                windows={windows}
                onParticipate={() => {
                  setTab("participa");
                }}
              />
            ),
          },
          { id: "participa", label: "Participa", content: <Adopt host={participaHost} /> },
          {
            id: "historia",
            label: "Historia",
            content: timeline?.(caseData.history) ?? <Timeline events={caseData.history} />,
          },
        ]}
      />
    </>
  );
}

/**
 * Shows a node that lives outside the tab panel. Tabs mounts only the open panel, so Participa
 * renders once into a stable host and the panel adopts it: the draft, the idempotency key and
 * the receipt survive a visit to another tab.
 */
function Adopt({ host }: { host: HTMLElement }) {
  const adopt = useCallback(
    (el: HTMLDivElement | null) => {
      el?.appendChild(host);
    },
    [host]
  );
  return <div ref={adopt} />;
}

/** The frame when the app gives none: a way back, the name, and the case once it loads. */
function PlainFrame({ caseId, onBack, children }: Parameters<CaseFrameSlot>[0]) {
  return <PlainFrameView caseId={caseId} onBack={onBack} render={children} />;
}

function PlainFrameView({
  caseId,
  onBack,
  render,
}: {
  caseId: number;
  onBack: () => void;
  render: (caseData: Case) => ReactNode;
}) {
  const kase = useCase(caseId);
  const participation = useParticipation(caseId);
  return (
    <Stack gap={6}>
      <div>
        <Button variant="ghost" size="sm" onClick={onBack}>
          ← Volver
        </Button>
      </div>
      <Heading level={1}>{participation.data?.project_name ?? "Proyecto"}</Heading>
      <QueryView query={kase} errorTitle="No se pudo cargar el proyecto">
        {render}
      </QueryView>
    </Stack>
  );
}

/** The plain history, when the app gives no shared timeline. */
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
            <Text>{describeStep(e)}</Text>
            <Text tone="muted" size="sm">
              {[e.actor === null ? null : actorLabel(e.actor), e.legal_source]
                .filter((part) => part !== null)
                .join(" · ")}
            </Text>
          </Stack>
        </div>
      ))}
    </Stack>
  );
}
