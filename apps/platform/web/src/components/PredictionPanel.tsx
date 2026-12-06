import type { CitedNumber, Prediction } from "@/api/client";

import { formatCitation } from "./citations";
import { SIN_EVIDENCIA } from "./similaresReportMarkdown";

function CitedNumberLine({ label, cited }: { label: string; cited: CitedNumber | null }) {
  if (cited === null) {
    return (
      <p>
        <strong>{label}:</strong> {SIN_EVIDENCIA}.
      </p>
    );
  }
  return (
    <div>
      <p>
        <strong>{label}:</strong> {cited.value}
      </p>
      <ul>
        {cited.citations.map((citation, index) => (
          <li key={index}>{formatCitation(citation)}</li>
        ))}
      </ul>
    </div>
  );
}

interface Props {
  prediction: Prediction;
}

/** Section 5: the prediction, every number with its citations. */
export function PredictionPanel({ prediction }: Props) {
  return (
    <div>
      <CitedNumberLine label="Días hasta la RCA" cited={prediction.dias_hasta_rca} />
      <CitedNumberLine label="Rondas ICSARA esperadas" cited={prediction.icsara_rounds} />
      {prediction.problemas_esperados.length > 0 ? (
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
      ) : (
        <p>
          <strong>Problemas esperados:</strong> {SIN_EVIDENCIA}.
        </p>
      )}
      {prediction.outcome_prevalence.length > 0 && (
        <p>
          <strong>Resultados de los similares:</strong>{" "}
          {prediction.outcome_prevalence
            .map((p) => `${p.outcome}: ${String(Math.round(p.share * 100))}%`)
            .join(", ")}
        </p>
      )}
      {prediction.note !== "" && <p>{prediction.note}</p>}
    </div>
  );
}
