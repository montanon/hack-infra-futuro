import { QueryView } from "@hif/web/query";
import {
  Badge,
  Card,
  Notice,
  PageHeader,
  Skeleton,
  Stack,
  Text,
  TwoColumn,
  type Crumb,
} from "@hif/web/ui";
import type { ReactNode } from "react";

import type { Case, Project } from "@/api/client";
import type { ParticipationWindow } from "@/api/participation";

import { caseKind, KIND_BADGE, nextDeadline, simulationLabel } from "./caseFacts";
import { useCaseFrameData, type CaseFrameLoaders } from "./data";
import { ProcessRibbon } from "./ProcessRibbon";
import { ProjectCard } from "./ProjectCard";

export const READ_ONLY_BANNER = "Este es el expediente real, tal como ocurrió. Solo lectura.";

interface FrameParts {
  /** The h1; the project's name when the role has nothing better. */
  title?: ReactNode;
  breadcrumb?: Crumb[] | undefined;
  /** The role's own words after the badge and the simulation's label: "EIA · 5 regiones". */
  context?: ReactNode;
  /** The follow button. A real expediente never notifies, so it is not offered there. */
  follow?: ReactNode;
  /** The header's other actions. */
  actions?: ReactNode;
  /** More lines under "Próximo plazo": the titular's "Adenda vence el …". */
  deadlines?: ReactNode;
  /** A line under the ribbon's current stage. */
  ribbonNote?: ReactNode;
}

interface CaseFrameProps extends FrameParts {
  caseData: Case;
  project?: Project | null;
  /** The case's own expediente name (from its participation), to pick its titular. */
  expedienteName?: string | null;
  windows?: readonly ParticipationWindow[];
  documents?: number | undefined;
  /** The role's main content. */
  children: ReactNode;
}

function Deadlines({
  windows,
  more,
}: {
  windows: readonly ParticipationWindow[];
  more: ReactNode;
}) {
  const participation = nextDeadline(windows);
  const extra = more !== undefined && more !== null && more !== false;
  return (
    <Card title="Próximo plazo">
      <Stack gap={2}>
        {participation !== null && <Text size="sm">{participation}</Text>}
        {extra && more}
        {participation === null && !extra && (
          <Text size="sm" tone="muted">
            No hay plazos en curso
          </Text>
        )}
      </Stack>
    </Card>
  );
}

type HeaderProps = Pick<FrameParts, "breadcrumb" | "context" | "follow" | "actions"> & {
  caseData: Case;
  title: ReactNode;
};

/** The header: the badge, the simulation's label and the role's context under the h1. */
function FrameHeader({ caseData, title, breadcrumb = [], context, follow, actions }: HeaderProps) {
  const kind = caseKind(caseData.mode);
  const line = [simulationLabel(caseData), context].filter((p) => p !== null && p !== undefined);
  return (
    <PageHeader
      title={title}
      breadcrumb={breadcrumb}
      context={
        <>
          {kind !== null && (
            <Badge tone={kind === "real" ? "info" : "warning"}>{KIND_BADGE[kind]}</Badge>
          )}
          {line.map((part, i) => (
            <span key={i}>
              {i > 0 || kind !== null ? " · " : ""}
              {part}
            </span>
          ))}
        </>
      }
      actions={
        <>
          {kind !== "real" && follow}
          {actions}
        </>
      }
    />
  );
}

/**
 * The page every role's case view shares: header with the EXPEDIENTE REAL / SIMULACIÓN badge, the
 * read-only banner for a real expediente, the ribbon of SEIA stages, then the role's content beside
 * the rail (next deadline, project card).
 */
export function CaseFrame({
  caseData,
  title,
  deadlines,
  ribbonNote,
  project = null,
  expedienteName = null,
  windows = [],
  documents,
  children,
  ...header
}: CaseFrameProps) {
  return (
    <Stack gap={6}>
      <FrameHeader
        {...header}
        caseData={caseData}
        title={title ?? project?.name ?? `Caso #${String(caseData.id)}`}
      />
      {caseData.mode === "replay" && <Notice tone="info" title={READ_ONLY_BANNER} />}
      <ProcessRibbon state={caseData.state} history={caseData.history} note={ribbonNote} />
      <TwoColumn
        main={children}
        rail={
          <Stack gap={4}>
            <Deadlines windows={windows} more={deadlines} />
            {project !== null && (
              <ProjectCard
                project={project}
                history={caseData.history}
                expedienteName={expedienteName}
                documents={documents}
              />
            )}
          </Stack>
        }
      />
    </Stack>
  );
}

interface LoadedCaseFrameProps extends FrameParts {
  caseId: number;
  loaders: CaseFrameLoaders;
  /** The role's main content, given the loaded case. */
  children: (caseData: Case) => ReactNode;
}

/** The frame with its own data: the case first, the rail's parts as they arrive. */
export function LoadedCaseFrame({ caseId, loaders, children, ...parts }: LoadedCaseFrameProps) {
  const data = useCaseFrameData(caseId, loaders);
  return (
    <QueryView
      query={data.case}
      loading={<Skeleton label="Cargando el caso" />}
      errorTitle="No se pudo cargar el caso"
    >
      {(caseData) => (
        <CaseFrame
          {...parts}
          title={parts.title ?? data.participation.data?.project_name ?? undefined}
          caseData={caseData}
          project={data.project.data ?? null}
          expedienteName={data.participation.data?.expediente_name ?? null}
          windows={data.participation.data?.windows ?? []}
          documents={data.documents.data?.length}
        >
          {children(caseData)}
        </CaseFrame>
      )}
    </QueryView>
  );
}
