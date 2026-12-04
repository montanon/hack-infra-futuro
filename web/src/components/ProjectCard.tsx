import { STATUS_COLORS } from "@/map/projectLayers";
import type { ProjectSelection } from "@/map/projectLayers";
import type { Project } from "@/map/seed";

interface Props {
  selection: ProjectSelection;
  onClose: () => void;
}

function StatusBadge({ status }: { status: Project["status"] }) {
  const [r, g, b] = STATUS_COLORS[status];
  const rgb = [r, g, b].join(",");
  return (
    <span className="status-badge" style={{ backgroundColor: `rgb(${rgb})` }}>
      {status}
    </span>
  );
}

function ProjectDetail({ project }: { project: Project }) {
  return (
    <dl className="project-fields">
      <dt>Comuna</dt>
      <dd>{project.comuna}</dd>
      <dt>Estado</dt>
      <dd>
        <StatusBadge status={project.status} />
      </dd>
      <dt>Sector</dt>
      <dd>{project.sector}</dd>
      <dt>Presentación</dt>
      <dd>{project.presentation}</dd>
      <dt>Año</dt>
      <dd>{project.year}</dd>
    </dl>
  );
}

const CLUSTER_SAMPLE_SIZE = 6;

/** Info card: renders whatever the map emitted — a single project or a hexagon bin. */
export function ProjectCard({ selection, onClose }: Props) {
  switch (selection.kind) {
    case "none":
      return (
        <aside className="project-card project-card-empty">
          <p>Selecciona un proyecto en el mapa.</p>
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
          {sample.length > 0 ? (
            <ul className="cluster-list">
              {sample.map((p) => (
                <li key={p.id}>
                  {p.name} — {p.status}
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
