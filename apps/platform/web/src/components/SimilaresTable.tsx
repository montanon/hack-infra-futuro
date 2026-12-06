import type { CSSProperties } from "react";

import type { Similar } from "@/api/client";
import { OUTCOME_COLORS, OUTCOME_LABELS } from "@/map/outcomes";

import { coverageLabel, estadoOutcome, inventoryLine } from "./similaresLabels";

interface Props {
  similars: Similar[];
  onHoverSimilar?: ((id: string | null) => void) | undefined;
  onSelectSimilar?: ((id: string) => void) | undefined;
  onOpenFicha?: ((seiaId: number) => void) | undefined;
}

const chip: CSSProperties = {
  display: "inline-block",
  padding: "0 var(--space-2)",
  border: "var(--border-width) solid var(--color-border)",
  borderRadius: "var(--radius-lg)",
  fontSize: "0.85em",
};

/** Section 1: the similar projects as compact cards, with score, estado and reasons. */
export function SimilaresTable({ similars, onHoverSimilar, onSelectSimilar, onOpenFicha }: Props) {
  if (similars.length === 0) {
    return null;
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
        const line = inventoryLine(similar);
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
              <strong>{similar.name ?? id}</strong>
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
            {line !== null ? (
              <small className="similar-inventory" style={{ opacity: 0.7 }}>
                {line}
              </small>
            ) : null}
            <div style={{ display: "flex", flexWrap: "wrap", gap: "var(--space-1)" }}>
              {similar.reasons.map((reason) => (
                <span key={reason} className="similar-reason" style={chip}>
                  {reason}
                </span>
              ))}
            </div>
            <small>{coverageLabel(similar.expediente_coverage)}</small>
            {onOpenFicha ? (
              <button
                type="button"
                className="similares-consulta__clear"
                style={{ justifySelf: "start" }}
                onClick={(event) => {
                  event.stopPropagation();
                  onOpenFicha(Number(id));
                }}
              >
                Ver ficha
              </button>
            ) : null}
          </li>
        );
      })}
    </ul>
  );
}
