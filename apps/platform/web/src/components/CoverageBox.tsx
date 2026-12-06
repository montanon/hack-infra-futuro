import type { Coverage } from "@/api/client";

interface Props {
  coverage: Coverage;
}

/** Section 6: coverage and caveats. Always visible, even when everything else is empty:
 *  what the report does not cover is part of the report. */
export function CoverageBox({ coverage }: Props) {
  return (
    <aside className="coverage-box" aria-label="Cobertura del resultado">
      <dl>
        <dt>Etapa de matching</dt>
        <dd>{coverage.stage}</dd>
        <dt>Criterios ampliados</dt>
        <dd>{coverage.widened.length > 0 ? coverage.widened.join(", ") : "ninguno"}</dd>
        <dt>Proyectos considerados</dt>
        <dd>{coverage.considered}</dd>
        <dt>Similares sin expediente disponible</dt>
        <dd>
          {coverage.sin_expediente.length > 0 ? coverage.sin_expediente.join(", ") : "ninguno"}
        </dd>
        <dt>Similares sin problemas minados</dt>
        <dd>{coverage.sin_problemas.length > 0 ? coverage.sin_problemas.join(", ") : "ninguno"}</dd>
      </dl>
      {coverage.nota !== "" && <p>{coverage.nota}</p>}
    </aside>
  );
}
