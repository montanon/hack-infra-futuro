import { useState, type ReactNode } from "react";

import type { Prediction, SimilaresResult } from "@/api/client";

import { citedSummary, formatCitation, outcomeShare } from "./citations";
import { CoverageBox } from "./CoverageBox";
import { ExpedienteHistory } from "./ExpedienteHistory";
import { ProblemCatalog } from "./ProblemCatalog";
import { SimilaresObservaciones } from "./SimilaresObservaciones";
import { SimilaresTable } from "./SimilaresTable";
import { minedLine } from "./similaresLabels";
import { reportToMarkdown } from "./similaresReportMarkdown";
import { UnifiedTimeline } from "./UnifiedTimeline";

interface Props {
  report: SimilaresResult;
  /** The queried point, shown in the header as "lat, lon". */
  point?: { lat: number; lng: number };
  onClear?: () => void;
  onHoverSimilar?: ((id: string | null) => void) | undefined;
  onSelectSimilar?: ((id: string) => void) | undefined;
  onOpenFicha?: ((seiaId: number) => void) | undefined;
}

const sectionStyle = { marginBottom: "var(--space-4)" } as const;

function hasPrediction(prediction: Prediction): boolean {
  return (
    prediction.dias_hasta_rca !== null ||
    prediction.icsara_rounds !== null ||
    prediction.problemas_esperados.length > 0 ||
    prediction.outcome_prevalence.length > 0
  );
}

/** Only the prediction fields that have a value; the caller omits the section when none do. */
function PredictionSection({ prediction }: { prediction: Prediction }) {
  const numbers: [string, Prediction["dias_hasta_rca"], string][] = [
    ["Días hasta la RCA", prediction.dias_hasta_rca, "días"],
    ["Rondas ICSARA", prediction.icsara_rounds, ""],
  ];
  return (
    <div>
      {numbers.map(([label, cited, unit]) =>
        cited === null ? null : (
          <div key={label}>
            <p>
              <strong>{label}:</strong> {citedSummary(cited, unit)}
            </p>
            <ul>
              {cited.citations.map((citation, index) => (
                <li key={index}>{formatCitation(citation)}</li>
              ))}
            </ul>
          </div>
        )
      )}
      {prediction.problemas_esperados.length > 0 && (
        <div>
          <p>
            <strong>Problemas esperados:</strong>
          </p>
          <ul>
            {prediction.problemas_esperados.map((entry) => (
              <li key={`${entry.theme}/${entry.kind ?? ""}`}>
                {entry.theme} / {entry.kind ?? "sin tipo"} (
                {entry.citations.map(formatCitation).join("; ")})
              </li>
            ))}
          </ul>
        </div>
      )}
      {prediction.outcome_prevalence.length > 0 && (
        <div>
          <p>
            <strong>Resultados de los similares:</strong>
          </p>
          <ul>
            {prediction.outcome_prevalence.map((p) => (
              <li key={p.label}>
                {outcomeShare(p.label_es, p.fraction)} ({p.citations.length} expediente(s):{" "}
                {p.citations.join(", ")})
              </li>
            ))}
          </ul>
        </div>
      )}
      {prediction.note !== "" && <p>{prediction.note}</p>}
    </div>
  );
}

/**
 * The similar-projects report. Sections in a fixed order; a section with no data is left out,
 * and the rest are numbered in sequence. The coverage section is always there. "Copiar
 * informe" serializes the whole report to one markdown document in the clipboard.
 */
export function SimilaresReport({
  report,
  point,
  onClear,
  onHoverSimilar,
  onSelectSimilar,
  onOpenFicha,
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

  const withExpediente = report.similars.filter((s) => s.expediente !== null);
  const sections: { label: string; title: string; body: ReactNode }[] = [];
  if (report.similars.length > 0) {
    sections.push({
      label: "Proyectos similares",
      title: "Proyectos similares",
      body: (
        <SimilaresTable
          similars={report.similars}
          onHoverSimilar={onHoverSimilar}
          onSelectSimilar={onSelectSimilar}
          onOpenFicha={onOpenFicha}
        />
      ),
    });
  }
  if (withExpediente.length > 0) {
    sections.push({
      label: "Historial de cada expediente",
      title: "Historial de cada expediente",
      body: <ExpedienteHistory similars={withExpediente} />,
    });
  }
  if (report.timeline.length > 0) {
    sections.push({
      label: "Línea de tiempo unificada",
      title: "Línea de tiempo unificada",
      body: <UnifiedTimeline timeline={report.timeline} />,
    });
  }
  if (report.catalog.length > 0) {
    sections.push({
      label: "Catálogo unificado de problemas",
      title: "Catálogo unificado de problemas",
      body: <ProblemCatalog catalog={report.catalog} />,
    });
  }
  if (hasPrediction(report.prediction)) {
    sections.push({
      label: "Predicción",
      title: "Predicción",
      body: <PredictionSection prediction={report.prediction} />,
    });
  }
  if (report.similars.length > 0) {
    sections.push({
      label: "Observaciones y rechazos de los similares",
      title: "Observaciones y rechazos de los similares",
      body: <SimilaresObservaciones similars={report.similars} />,
    });
  }
  sections.push({
    label: "Cobertura del resultado",
    title: "Cobertura del resultado",
    body: (
      <>
        <CoverageBox coverage={report.coverage} />
        <p>{minedLine(report.similars)}</p>
      </>
    ),
  });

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

      {sections.map((section, index) => (
        <section key={section.label} style={sectionStyle} aria-label={section.label}>
          <h4>
            {String(index + 1)}. {section.title}
          </h4>
          {section.body}
        </section>
      ))}
    </article>
  );
}
