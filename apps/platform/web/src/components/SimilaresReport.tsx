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
}

/**
 * The similar-projects report. Sections in a fixed order; a section without evidence says
 * "sin evidencia en el corpus" instead of disappearing. "Copiar informe" serializes the
 * whole report to one markdown document in the clipboard.
 */
export function SimilaresReport({ report }: Props) {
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
    <article className="similares-report" aria-label="Informe de proyectos similares">
      <header>
        <h3>Informe de proyectos similares</h3>
        <button type="button" onClick={copyReport}>
          {copied ? "Informe copiado" : "Copiar informe"}
        </button>
      </header>

      <section aria-label="Proyectos similares">
        <h4>1. Proyectos similares</h4>
        <SimilaresTable similars={report.similars} />
      </section>

      <section aria-label="Historial de cada expediente">
        <h4>2. Historial de cada expediente</h4>
        <ExpedienteHistory similars={report.similars} />
      </section>

      <section aria-label="Línea de tiempo unificada">
        <h4>3. Línea de tiempo unificada</h4>
        <UnifiedTimeline timeline={report.timeline} />
      </section>

      <section aria-label="Catálogo unificado de problemas">
        <h4>4. Catálogo unificado de problemas</h4>
        <ProblemCatalog catalog={report.catalog} />
      </section>

      <section aria-label="Predicción">
        <h4>5. Predicción</h4>
        <PredictionPanel prediction={report.prediction} />
      </section>

      <section aria-label="Cobertura del resultado">
        <h4>6. Cobertura del resultado</h4>
        <CoverageBox coverage={report.coverage} />
      </section>
    </article>
  );
}
