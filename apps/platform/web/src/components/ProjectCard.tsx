import {
  OUTCOMES,
  OUTCOME_COLORS,
  OUTCOME_FULL_LABELS,
  OUTCOME_LABELS,
  tallyOutcomes,
} from "@/map/outcomes";
import type { ProjectSelection } from "@/map/projectLayers";
import type { Project } from "@/map/dataset";

interface Props {
  selection: ProjectSelection;
  onClose: () => void;
}

function StatusBadge({ status }: { status: Project["status"] }) {
  const [r, g, b] = OUTCOME_COLORS[status];
  const rgb = [r, g, b].join(",");
  return (
    <span
      className="status-badge"
      style={{ backgroundColor: `rgb(${rgb})` }}
      title={OUTCOME_FULL_LABELS[status]}
    >
      {OUTCOME_LABELS[status]}
    </span>
  );
}

const NO_DATA = "Sin información";

function ProjectDetail({ project }: { project: Project }) {
  return (
    <dl className="project-fields">
      <dt>Comuna</dt>
      <dd>{project.comuna ?? NO_DATA}</dd>
      <dt>Estado</dt>
      <dd>
        <StatusBadge status={project.status} />
      </dd>
      <dt>Sector</dt>
      <dd>{project.sector ?? NO_DATA}</dd>
      <dt>Instrumento</dt>
      <dd>{project.instrument ?? NO_DATA}</dd>
      <dt>Año</dt>
      <dd>{project.year ?? NO_DATA}</dd>
      {/* HIF-167: the muted style on the map is explained here, in the project's own card. */}
      {project.locationUnvalidated && (
        <>
          <dt>Ubicación</dt>
          <dd>Declarada por el titular; ubicación declarada no validada por el SEA.</dd>
        </>
      )}
    </dl>
  );
}

/**
 * What became of the projects behind one symbol. The symbol is coloured by the outcome most of
 * them reached, which tells the reader nothing about the rest: this is where the rest is.
 */
function OutcomeBreakdown({ projects }: { projects: Project[] }) {
  const tally = tallyOutcomes(projects);
  const present = OUTCOMES.filter((outcome) => tally[outcome] > 0);
  if (present.length === 0) return null;
  return (
    <ul className="outcome-breakdown">
      {present.map((outcome) => (
        <li key={outcome}>
          <span
            className="outcome-swatch"
            style={{ backgroundColor: `rgb(${OUTCOME_COLORS[outcome].join(",")})` }}
          />
          {OUTCOME_LABELS[outcome]}
          <strong data-testid={`outcome-count-${outcome}`}>{tally[outcome]}</strong>
        </li>
      ))}
    </ul>
  );
}

const CLUSTER_SAMPLE_SIZE = 6;

/** Info card: renders whatever the map emitted — a single project or a hexagon bin. */
export function ProjectCard({ selection, onClose }: Props) {
  switch (selection.kind) {
    case "none":
      return (
        <aside className="project-card project-card-empty">
          {/* The gestures (HIF-169): click = ficha, double-click = consulta de similares. */}
          <p>
            Selecciona un proyecto en el mapa para ver su ficha. Doble clic en cualquier punto para
            consultar proyectos similares ahí.
          </p>
        </aside>
      );
    case "project":
      return (
        <article className="project-card" aria-label="Detalle del proyecto">
          <header className="project-card-header">
            <h3>{selection.project.name}</h3>
            <button type="button" aria-label="Cerrar" onClick={onClose}>
              ×
            </button>
          </header>
          <ProjectDetail project={selection.project} />
        </article>
      );
    case "cluster": {
      const sample = selection.projects.slice(0, CLUSTER_SAMPLE_SIZE);
      const rest = selection.count - sample.length;
      return (
        <article className="project-card" aria-label="Zona con varios proyectos">
          <header className="project-card-header">
            <h3>{selection.count} proyectos en la zona</h3>
            <button type="button" aria-label="Cerrar" onClick={onClose}>
              ×
            </button>
          </header>
          <OutcomeBreakdown projects={selection.projects} />
          {sample.length > 0 ? (
            <ul className="cluster-list">
              {sample.map((p) => (
                <li key={p.id}>
                  {p.name} — {OUTCOME_LABELS[p.status]}
                </li>
              ))}
            </ul>
          ) : null}
          {rest > 0 ? <p className="cluster-more">…y {rest} más</p> : null}
        </article>
      );
    }
  }
}
