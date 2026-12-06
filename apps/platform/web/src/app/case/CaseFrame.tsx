import { QueryView } from "@hif/web/query";
import {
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

import { caseKind, nextDeadline, simulationLabel } from "./caseFacts";
import { useCaseFrameData, type CaseFrameLoaders } from "./data";
import { fichaOf, FOOTER, seiaExpediente } from "./ficha";
import { ProjectRail, SourceLink } from "./ProjectFacts";
import { FichaChips, WhereItStands } from "./WhereItStands";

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
  /** The day "días en evaluación" counts to while the case is open; now by default. */
  today?: Date;
  /**
   * The rail's "El proyecto" card (¿Qué es? ¿Dónde pasa?). A role whose main column already says
   * so (the vecino's Resumen) sets false: the rail keeps the next deadline and "Ver fuente".
   */
  projectInRail?: boolean | undefined;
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

type RailProps = Pick<CaseFrameProps, "caseData" | "windows" | "documents" | "deadlines"> & {
  project: Project | null;
  expedienteName: string | null;
  projectInRail: boolean;
};

/** The next deadline, then the project's card, or only its source when the main column has the facts. */
function Rail({
  caseData,
  project,
  expedienteName,
  windows = [],
  deadlines,
  documents,
  projectInRail,
}: RailProps) {
  return (
    <Stack gap={4}>
      <Deadlines windows={windows} more={deadlines} />
      {project !== null &&
        (projectInRail ? (
          <ProjectRail
            project={project}
            history={caseData.history}
            expedienteName={expedienteName}
            documents={documents}
          />
        ) : (
          <SourceLink url={seiaExpediente(project, expedienteName)?.url ?? null} />
        ))}
    </Stack>
  );
}

type HeaderProps = Pick<FrameParts, "breadcrumb" | "context" | "follow" | "actions"> & {
  caseData: Case;
  title: ReactNode;
  project: Project | null;
  expedienteName: string | null;
};

/** The chips, then the name, then titular, investment and source, the simulation's label and the role's context. */
function FrameHeader({
  caseData,
  title,
  project,
  expedienteName,
  breadcrumb = [],
  context,
  follow,
  actions,
}: HeaderProps) {
  const kind = caseKind(caseData.mode);
  const ficha = fichaOf(project, caseData.history, expedienteName);
  const line = [
    ficha.titular,
    ficha.investment === null ? null : `Inversión ${ficha.investment}`,
    ficha.url === null ? null : <SourceLink url={ficha.url} />,
    simulationLabel(caseData),
    context,
  ].filter((p) => p !== null && p !== undefined);
  return (
    <Stack gap={2}>
      <FichaChips caseData={caseData} project={project} expedienteName={expedienteName} />
      <PageHeader
        title={title}
        breadcrumb={breadcrumb}
        context={
          line.length === 0
            ? undefined
            : line.map((part, i) => (
                <span key={i}>
                  {i > 0 ? " · " : ""}
                  {part}
                </span>
              ))
        }
        actions={
          <>
            {kind !== "real" && follow}
            {actions}
          </>
        }
      />
    </Stack>
  );
}

/**
 * The page every role's case view shares: header with the EXPEDIENTE REAL / SIMULACIÓN badge, the
 * read-only banner for a real expediente, the ribbon of SEIA stages, then the role's content beside
 * the rail (next deadline, then the project card or, with `projectInRail={false}`, its source).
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
  today = new Date(),
  projectInRail = true,
  children,
  ...header
}: CaseFrameProps) {
  return (
    <Stack gap={6}>
      <FrameHeader
        {...header}
        caseData={caseData}
        project={project}
        expedienteName={expedienteName}
        title={title ?? project?.name ?? `Caso #${String(caseData.id)}`}
      />
      {caseData.mode === "replay" && <Notice tone="info" title={READ_ONLY_BANNER} />}
      <WhereItStands
        caseData={caseData}
        project={project}
        expedienteName={expedienteName}
        note={ribbonNote}
        today={today}
      />
      <TwoColumn
        main={children}
        rail={
          <Rail
            caseData={caseData}
            project={project}
            expedienteName={expedienteName}
            windows={windows}
            deadlines={deadlines}
            documents={documents}
            projectInRail={projectInRail}
          />
        }
      />
      <footer>
        <Text size="sm" tone="muted">
          {FOOTER}
        </Text>
      </footer>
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
