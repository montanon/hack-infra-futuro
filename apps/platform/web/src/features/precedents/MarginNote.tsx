// One finding written in the margin of the DIA: the agent's advice, where it looked, and the
// precedent's SEA text it came from. The titular can mark it "Revisado" or "Descartar" once the
// reading is over; the evaluador sees the titular's choice only as an unverified declaration.
import { Badge, Button, type Tone } from "@hif/web/ui";
import { useState, type ReactNode } from "react";

import type { Disposition } from "./dispositions";
import type { CoverageStatus, Finding } from "./types";

export type OutlineMode = "titular" | "evaluador";

/** Status as icon + word, never colour alone. */
const STATUS_META: Record<CoverageStatus, { icon: string; label: string; tone: Tone }> = {
  cubierto: { icon: "✓", label: "Cubierto", tone: "success" },
  parcial: { icon: "◐", label: "Parcial", tone: "info" },
  no_encontrado: { icon: "○", label: "No encontrado", tone: "warning" },
};

/** A status's icon, hidden from screen readers (the word beside it carries the meaning). */
export function StatusIcon({ status }: { status: CoverageStatus }) {
  return (
    <span className="hif-status-icon" aria-hidden="true">
      {STATUS_META[status].icon}
    </span>
  );
}

const DISPOSITION_LABEL: Record<Disposition, { icon: string; label: string }> = {
  revisado: { icon: "✓", label: "Revisado" },
  descartado: { icon: "✕", label: "Descartado" },
};

interface MarginNoteProps {
  finding: Finding;
  mode: OutlineMode;
  disposition?: Disposition | undefined;
  /** Shows the one-click buttons (titular mode, once the reading is done). */
  actionable?: boolean;
  onDispose?: ((findingId: string, d: Disposition | null) => void) | undefined;
}

function whereLine(finding: Finding, mode: OutlineMode): string {
  if (mode === "evaluador") {
    return `Dónde mirar en la DIA: ${finding.where ?? "el agente no lo encontró en la DIA"}`;
  }
  return finding.where === null
    ? "No encontramos esto en tu DIA"
    : `Dónde en tu DIA: ${finding.where}`;
}

type Dispose = (d: Disposition | null) => void;

export function MarginNote({
  finding,
  mode,
  disposition,
  actionable = false,
  onDispose,
}: MarginNoteProps) {
  const dispose: Dispose = (d) => {
    onDispose?.(finding.id, d);
  };
  if (mode === "titular" && disposition !== undefined) {
    return (
      <ResolvedNote
        finding={finding}
        disposition={disposition}
        onUndo={
          actionable
            ? () => {
                dispose(null);
              }
            : undefined
        }
      />
    );
  }
  // A covered topic is the least urgent: in the titular's outline it starts as one line.
  if (mode === "titular" && finding.status === "cubierto") {
    return <CollapsibleNote finding={finding} actionable={actionable} dispose={dispose} />;
  }
  return (
    <FullNote
      finding={finding}
      mode={mode}
      disposition={disposition}
      actionable={actionable}
      dispose={dispose}
    />
  );
}

function ResolvedNote({
  finding,
  disposition,
  onUndo,
}: {
  finding: Finding;
  disposition: Disposition;
  onUndo: (() => void) | undefined;
}) {
  const meta = DISPOSITION_LABEL[disposition];
  return (
    <li
      className="hif-margin-note hif-margin-note--resolved"
      data-status={finding.status}
      data-disposition={disposition}
    >
      <span className="hif-margin-note__resolved-state">
        <span aria-hidden="true">{meta.icon}</span> {meta.label}
      </span>
      <span className="hif-margin-note__resolved-text">{finding.advice}</span>
      {onUndo !== undefined && (
        <Button variant="ghost" size="sm" onClick={onUndo}>
          Deshacer
        </Button>
      )}
    </li>
  );
}

/** "✓ Cubierto · advice · where" on one line; a click opens the full note, "Contraer" folds it. */
function CollapsibleNote({
  finding,
  actionable,
  dispose,
}: {
  finding: Finding;
  actionable: boolean;
  dispose: Dispose;
}) {
  const [open, setOpen] = useState(false);
  if (open) {
    const fold = (
      <Button
        variant="ghost"
        size="sm"
        aria-expanded="true"
        onClick={() => {
          setOpen(false);
        }}
      >
        Contraer
      </Button>
    );
    return (
      <FullNote
        finding={finding}
        mode="titular"
        actionable={actionable}
        dispose={dispose}
        extra={fold}
      />
    );
  }
  return (
    <li className="hif-margin-note hif-margin-note--compact" data-status={finding.status}>
      <button
        type="button"
        className="hif-margin-note__toggle"
        aria-expanded="false"
        onClick={() => {
          setOpen(true);
        }}
      >
        <span className="hif-margin-note__compact-state">
          <StatusIcon status={finding.status} /> {STATUS_META[finding.status].label}
        </span>
        <span aria-hidden="true">·</span>
        <span className="hif-margin-note__compact-text">{finding.advice}</span>
        {finding.where !== null && (
          <>
            <span aria-hidden="true">·</span>
            <span className="hif-margin-note__compact-where">{finding.where}</span>
          </>
        )}
      </button>
    </li>
  );
}

interface FullNoteProps {
  finding: Finding;
  mode: OutlineMode;
  disposition?: Disposition | undefined;
  actionable: boolean;
  dispose: Dispose;
  /** A control for the note's head (the fold of a covered note). */
  extra?: ReactNode;
}

function FullNote({ finding, mode, disposition, actionable, dispose, extra }: FullNoteProps) {
  const status = STATUS_META[finding.status];
  return (
    <li className="hif-margin-note" data-status={finding.status}>
      <div className="hif-margin-note__head">
        <Badge tone={status.tone}>
          <StatusIcon status={finding.status} /> {status.label}
        </Badge>
        <span className="hif-margin-note__where">{whereLine(finding, mode)}</span>
        {extra}
      </div>
      <p className="hif-margin-note__advice">{finding.advice}</p>
      <figure className="hif-margin-note__quote">
        <figcaption>Lo que el SEA pidió a {finding.precedent.project} (extracto)</figcaption>
        <blockquote>{finding.precedent.quote}</blockquote>
        <span className="hif-margin-note__ref">
          Expediente {finding.precedent.expediente} · {finding.precedent.problem_id}
        </span>
      </figure>
      {mode === "titular" && actionable && <NoteActions dispose={dispose} />}
      {mode === "evaluador" && disposition !== undefined && (
        <details className="hif-margin-note__declared">
          <summary>Declarado por el titular (no verificado)</summary>
          <p>
            <span aria-hidden="true">{DISPOSITION_LABEL[disposition].icon}</span>{" "}
            {DISPOSITION_LABEL[disposition].label}
          </p>
        </details>
      )}
    </li>
  );
}

function NoteActions({ dispose }: { dispose: Dispose }) {
  return (
    <div className="hif-margin-note__actions" role="group" aria-label="Tu respuesta">
      <Button
        size="sm"
        onClick={() => {
          dispose("revisado");
        }}
      >
        Revisado
      </Button>
      <Button
        size="sm"
        variant="ghost"
        onClick={() => {
          dispose("descartado");
        }}
      >
        Descartar
      </Button>
    </div>
  );
}
