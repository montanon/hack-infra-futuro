import { useState } from "react";

import type { SimilaresResult } from "@/api/client";

import { CoverageBox } from "./CoverageBox";
import { ExpedienteHistory } from "./ExpedienteHistory";
import { PredictionPanel } from "./PredictionPanel";
import { ProblemCatalog } from "./ProblemCatalog";
import { SimilaresTable } from "./SimilaresTable";
import { reportToMarkdown } from "./similaresReportMarkdown";
import { UnifiedTimeline } from "./UnifiedTimeline";

interface Props {
  report: SimilaresResult;
  /** The queried point, shown in the header as "lat, lon". */
  point?: { lat: number; lng: number };
  onClear?: () => void;
  onHoverSimilar?: ((id: string | null) => void) | undefined;
  onSelectSimilar?: ((id: string) => void) | undefined;
}

const sectionStyle = { marginBottom: "var(--space-4)" } as const;

/**
 * The similar-projects report. Sections in a fixed order; a section without evidence says
 * "sin evidencia en el corpus" instead of disappearing. "Copiar informe" serializes the
 * whole report to one markdown document in the clipboard.
 */
export function SimilaresReport({
  report,
  point,
  onClear,
  onHoverSimilar,
  onSelectSimilar,
}: Props) {
  const [copied, setCopied] = useState(false);

  const copyReport = () => {
    const markdown = reportToMarkdown(report);
    void navigator.clipboard.writeText(markdown).then(
      () => {
        setCopied(true);
      },
      () => {
        setCopied(false);
      }
    );
  };

  return (
    <article
      className="similares-report"
      aria-label="Informe de proyectos similares"
      style={{ overflowY: "auto" }}
    >
      <header style={{ marginBottom: "var(--space-3)" }}>
        <h3 style={{ margin: 0 }}>Proyectos similares</h3>
        {point ? (
          <p
            className="similares-consulta__point"
            data-testid="punto-consulta"
            style={{ margin: 0 }}
          >
            {point.lat.toFixed(4)}, {point.lng.toFixed(4)}
          </p>
        ) : null}
        <div style={{ display: "flex", gap: "var(--space-2)", marginTop: "var(--space-2)" }}>
          <button type="button" className="similares-consulta__clear" onClick={copyReport}>
            {copied ? "Informe copiado" : "Copiar informe"}
          </button>
          {onClear ? (
            <button type="button" className="similares-consulta__clear" onClick={onClear}>
              Limpiar consulta
            </button>
          ) : null}
        </div>
      </header>

      <section style={sectionStyle} aria-label="Proyectos similares">
        <h4>1. Proyectos similares</h4>
        <SimilaresTable
          similars={report.similars}
          onHoverSimilar={onHoverSimilar}
          onSelectSimilar={onSelectSimilar}
        />
      </section>

      <section style={sectionStyle} aria-label="Historial de cada expediente">
        <h4>2. Historial de cada expediente</h4>
        <ExpedienteHistory similars={report.similars} />
      </section>

      <section style={sectionStyle} aria-label="Línea de tiempo unificada">
        <h4>3. Línea de tiempo unificada</h4>
        <UnifiedTimeline timeline={report.timeline} />
      </section>

      <section style={sectionStyle} aria-label="Catálogo unificado de problemas">
        <h4>4. Catálogo unificado de problemas</h4>
        <ProblemCatalog catalog={report.catalog} />
      </section>

      <section style={sectionStyle} aria-label="Predicción">
        <h4>5. Predicción</h4>
        <PredictionPanel prediction={report.prediction} />
      </section>

      <section style={sectionStyle} aria-label="Cobertura del resultado">
        <h4>6. Cobertura del resultado</h4>
        <CoverageBox coverage={report.coverage} />
      </section>
    </article>
  );
}
