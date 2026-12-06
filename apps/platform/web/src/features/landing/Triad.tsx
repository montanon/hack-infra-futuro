import { AUDIENCES, LINKS, type AudienceId } from "./audiences";

// The triad: three parties at the corners of a triangle, what flows between them on its sides,
// and the shared expediente in the middle. The lines are SVG; the labels are HTML, so they stay
// sharp and readable at any width.

const CORNER: Record<AudienceId, { x: number; y: number }> = {
  empresas: { x: 50, y: 14 },
  gobierno: { x: 15, y: 82 },
  ciudadania: { x: 85, y: 82 },
};

function Icon({ id }: { id: AudienceId }) {
  switch (id) {
    case "empresas":
      return (
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d="M4 21V5l8-2v18M12 21V9l8 2v10M3 21h18M7 8h2M7 12h2M7 16h2M15 14h2M15 17h2" />
        </svg>
      );
    case "gobierno":
      return (
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d="M3 9l9-5 9 5M5 9v9M10 9v9M14 9v9M19 9v9M3 21h18M4 18h16" />
        </svg>
      );
    case "ciudadania":
      return (
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d="M9 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM3 20c0-3.3 2.7-6 6-6s6 2.7 6 6M16 11a2.5 2.5 0 1 0 0-5M18 14c1.8.6 3 2.3 3 4.5" />
        </svg>
      );
  }
}

const at = (x: number, y: number) => ({ left: `${String(x)}%`, top: `${String(y)}%` });

// Each side's label sits just outside its side, so it never covers the middle.
const LABEL_AT: Record<string, { x: number; y: number }> = {
  "empresas-gobierno": { x: 22, y: 44 },
  "gobierno-ciudadania": { x: 50, y: 82 },
  "ciudadania-empresas": { x: 78, y: 44 },
};

export function Triad() {
  return (
    <figure className="triad" aria-labelledby="triad-caption">
      <svg
        className="triad__lines"
        viewBox="0 0 100 100"
        preserveAspectRatio="none"
        aria-hidden="true"
      >
        {LINKS.map(({ from, to }) => (
          <line
            key={`${from}-${to}`}
            x1={CORNER[from].x}
            y1={CORNER[from].y}
            x2={CORNER[to].x}
            y2={CORNER[to].y}
            vectorEffect="non-scaling-stroke"
          />
        ))}
      </svg>
      {LINKS.map(({ from, to, label }) => (
        <span
          key={label}
          className="triad__link"
          style={at(
            LABEL_AT[`${from}-${to}`]?.x ?? (CORNER[from].x + CORNER[to].x) / 2,
            LABEL_AT[`${from}-${to}`]?.y ?? (CORNER[from].y + CORNER[to].y) / 2
          )}
        >
          {label}
        </span>
      ))}
      <div className="triad__center" style={at(50, 60)}>
        <strong>Un expediente</strong>
        <span>y un agente que cita sus fuentes</span>
      </div>
      {AUDIENCES.map((a) => (
        <a
          key={a.id}
          className="triad__node"
          href={`#${a.id}`}
          style={at(CORNER[a.id].x, CORNER[a.id].y)}
        >
          <span className="triad__icon">
            <Icon id={a.id} />
          </span>
          <span className="triad__name">{a.name}</span>
        </a>
      ))}
      <figcaption id="triad-caption" className="hif-sr-only">
        Tres actores alrededor de un mismo expediente: empresas con proyectos, agentes de gobierno y
        ciudadanía.
      </figcaption>
    </figure>
  );
}
