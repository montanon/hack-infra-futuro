import type { CSSProperties } from "react";

import type { Similar } from "@/api/client";
import { OUTCOME_COLORS, OUTCOME_LABELS } from "@/map/outcomes";

import { coverageLabel, estadoOutcome } from "./similaresLabels";
import { SIN_EVIDENCIA } from "./similaresReportMarkdown";

interface Props {
  similars: Similar[];
  onHoverSimilar?: ((id: string | null) => void) | undefined;
  onSelectSimilar?: ((id: string) => void) | undefined;
}

const chip: CSSProperties = {
  display: "inline-block",
  padding: "0 var(--space-2)",
  border: "var(--border-width) solid var(--color-border)",
  borderRadius: "var(--radius-lg)",
  fontSize: "0.85em",
};

/** Section 1: the similar projects as compact cards, with score, estado and reasons. */
export function SimilaresTable({ similars, onHoverSimilar, onSelectSimilar }: Props) {
  if (similars.length === 0) {
    return <p>{SIN_EVIDENCIA}.</p>;
  }
  return (
    <ul
      style={{
        listStyle: "none",
        margin: 0,
        padding: 0,
        display: "grid",
        gap: "var(--space-2)",
      }}
    >
      {similars.map((similar) => {
        const outcome = estadoOutcome(similar.estado);
        const [r, g, b] = OUTCOME_COLORS[outcome];
        const color = `rgb(${String(r)} ${String(g)} ${String(b)})`;
        const id = similar.id_expediente;
        return (
          <li
            key={id}
            data-testid="similar-card"
            onMouseEnter={() => onHoverSimilar?.(id)}
            onMouseLeave={() => onHoverSimilar?.(null)}
            onClick={() => onSelectSimilar?.(id)}
            style={{
              display: "grid",
              gap: "var(--space-1)",
              padding: "var(--space-2)",
              border: "var(--border-width) solid var(--color-border)",
              borderRadius: "var(--radius-sm)",
              cursor: onSelectSimilar ? "pointer" : undefined,
            }}
          >
            <div style={{ display: "flex", flexWrap: "wrap", gap: "var(--space-2)" }}>
              <strong>{id}</strong>
              <span
                className={`similar-estado similar-estado--${outcome}`}
                data-outcome={outcome}
                style={{ ...chip, borderColor: color, color }}
              >
                {similar.estado ?? OUTCOME_LABELS.unknown}
              </span>
              <span className="similar-score" style={chip} title="Puntaje">
                {similar.score}
              </span>
            </div>
            <div style={{ display: "flex", flexWrap: "wrap", gap: "var(--space-1)" }}>
              {similar.reasons.map((reason) => (
                <span key={reason} className="similar-reason" style={chip}>
                  {reason}
                </span>
              ))}
            </div>
            <small>{coverageLabel(similar.expediente_coverage)}</small>
          </li>
        );
      })}
    </ul>
  );
}
