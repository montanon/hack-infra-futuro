// The per-field review of "Nuevo ingreso" (HIF-246): a spinner while the agent works, then an
// icon with a word (never colour alone) and, under a field with something to look at, one card
// per topic. Chapter verdicts come from the recorded run, or from a live review of the edited text.
import { Badge, Button, Spinner } from "@hif/web/ui";
import type { ReactNode } from "react";

import type { Disposition } from "./dispositions";
import {
  LIVE_UNUSABLE,
  chapterStatus,
  openable,
  type ChapterReview,
  type ChapterStatus,
  type DatosCheck,
} from "./fieldReviewLogic";
import type { Finding } from "./types";

/** What one field shows under its input. */
export type FieldView =
  | { kind: "idle" }
  | { kind: "queued" }
  | { kind: "reviewing"; line: string }
  | { kind: "datos"; check: DatosCheck }
  | { kind: "chapter"; review: ChapterReview };

type Tone = "ok" | "bad" | "partial" | "neutral" | "muted";

const CHAPTER_META: Record<ChapterStatus, { icon: string; word: string; tone: Tone }> = {
  no_encontrado: {
    icon: "✗",
    word: "El SEA pidió esto a un proyecto similar y no lo encontramos en este texto",
    tone: "bad",
  },
  parcial: { icon: "◐", word: "Cubierto en parte", tone: "partial" },
  sin_observaciones: { icon: "✓", word: "Sin observaciones según precedentes", tone: "ok" },
  respondido: { icon: "●", word: "Respondido", tone: "neutral" },
};

const DISPOSED: Record<Disposition, string> = {
  revisado: "Lo corregiste",
  descartado: "Marcaste que no aplica",
};

function Line({ tone, icon, children }: { tone: Tone; icon?: ReactNode; children: ReactNode }) {
  return (
    <p className="hif-ingreso-review" data-tone={tone}>
      {icon !== undefined && (
        <span className="hif-ingreso-review__icon" aria-hidden="true">
          {icon}
        </span>
      )}
      <span>{children}</span>
    </p>
  );
}

interface FindingCardProps {
  finding: Finding;
  disposition: Disposition | undefined;
  onDispose: (findingId: string, d: Disposition | null) => void;
}

export function FindingCard({ finding, disposition, onDispose }: FindingCardProps) {
  if (disposition !== undefined) {
    return (
      <li className="hif-ingreso-card hif-ingreso-card--done" data-disposition={disposition}>
        <span className="hif-ingreso-card__done-state">{DISPOSED[disposition]}</span>
        <span className="hif-ingreso-card__done-text">{finding.advice}</span>
        <Button
          variant="ghost"
          size="sm"
          onClick={() => {
            onDispose(finding.id, null);
          }}
        >
          Deshacer
        </Button>
      </li>
    );
  }
  return (
    <li className="hif-ingreso-card" data-status={finding.status}>
      <p className="hif-ingreso-card__label">
        Observación del agente{" "}
        <Badge tone={finding.status === "no_encontrado" ? "warning" : "info"}>
          {finding.status === "no_encontrado" ? "○ No encontrado" : "◐ Parcial"}
        </Badge>
      </p>
      <p className="hif-ingreso-card__advice">{finding.advice}</p>
      <p className="hif-ingreso-card__where">
        {finding.where === null ? "No lo encontramos en este capítulo" : `Dónde: ${finding.where}`}
      </p>
      <figure className="hif-ingreso-card__quote">
        <figcaption>Lo que el SEA pidió a {finding.precedent.project} (extracto)</figcaption>
        <blockquote>{finding.precedent.quote}</blockquote>
      </figure>
      <div className="hif-ingreso-card__actions" role="group" aria-label="Tu respuesta">
        <Button
          size="sm"
          onClick={() => {
            onDispose(finding.id, "revisado");
          }}
        >
          Lo corregí
        </Button>
        <Button
          size="sm"
          variant="ghost"
          onClick={() => {
            onDispose(finding.id, "descartado");
          }}
        >
          No aplica
        </Button>
      </div>
    </li>
  );
}

function LiveLabel({ model }: { model: string | null }) {
  return (
    <span className="hif-ingreso-review__live">
      Revisión en vivo{model === null ? "" : ` · ${model}`}:{" "}
    </span>
  );
}

interface FieldReviewProps {
  view: FieldView;
  dispositions: Record<string, Disposition>;
  onDispose: (findingId: string, d: Disposition | null) => void;
  /** Review the field again (a live review that failed). */
  onRetry?: (() => void) | undefined;
  /** The screen can review an edited text live. */
  liveEnabled?: boolean;
}

export function FieldReview({
  view,
  dispositions,
  onDispose,
  onRetry,
  liveEnabled = false,
}: FieldReviewProps) {
  switch (view.kind) {
    case "idle":
      return null;
    case "queued":
      return <Line tone="muted">En espera de revisión…</Line>;
    case "reviewing":
      return (
        <p className="hif-ingreso-review" data-tone="working" aria-live="polite">
          <Spinner />
          <span>{view.line}</span>
        </p>
      );
    case "datos":
      return view.check.ok ? (
        <Line tone="ok" icon="✓">
          Completo
        </Line>
      ) : (
        <>
          <Line tone="bad" icon="✗">
            Revisa este dato
          </Line>
          <div className="hif-ingreso-card hif-ingreso-card--datum" role="alert">
            {view.check.message}
          </div>
        </>
      );
    case "chapter":
      return (
        <ChapterResult
          review={view.review}
          dispositions={dispositions}
          onDispose={onDispose}
          onRetry={onRetry}
          liveEnabled={liveEnabled}
        />
      );
  }
}

function Failed({ message, onRetry }: { message: string; onRetry?: (() => void) | undefined }) {
  return (
    <div className="hif-ingreso-card hif-ingreso-card--error" role="status">
      <span>{message}</span>
      {onRetry !== undefined && (
        <Button size="sm" variant="ghost" onClick={onRetry}>
          Reintentar
        </Button>
      )}
    </div>
  );
}

function ChapterResult({
  review,
  dispositions,
  onDispose,
  onRetry,
  liveEnabled,
}: {
  review: ChapterReview;
  dispositions: Record<string, Disposition>;
  onDispose: (findingId: string, d: Disposition | null) => void;
  onRetry?: (() => void) | undefined;
  liveEnabled: boolean;
}) {
  const liveNote = liveEnabled
    ? "Pendiente de revisión en vivo."
    : "La revisión en vivo no está habilitada en esta demo.";
  switch (review.kind) {
    case "empty":
      return <Line tone="muted">Sin texto</Line>;
    case "unrecorded":
      return (
        <Line tone="muted">La corrida grabada no leyó texto para este capítulo. {liveNote}</Line>
      );
    case "edited":
      return (
        <Line tone="muted">Editaste el texto: la revisión grabada ya no aplica. {liveNote}</Line>
      );
    case "live_failed":
      return <Failed message={review.message} onRetry={onRetry} />;
    case "live":
      return (
        <LiveChapter
          review={review}
          dispositions={dispositions}
          onDispose={onDispose}
          onRetry={onRetry}
        />
      );
    case "recorded":
      return <FindingsResult review={review} dispositions={dispositions} onDispose={onDispose} />;
  }
}

function LiveChapter({
  review,
  dispositions,
  onDispose,
  onRetry,
}: {
  review: Extract<ChapterReview, { kind: "live" }>;
  dispositions: Record<string, Disposition>;
  onDispose: (findingId: string, d: Disposition | null) => void;
  onRetry?: (() => void) | undefined;
}) {
  if (review.findings.length === 0 && review.reason !== "sin_precedentes") {
    return <Failed message={LIVE_UNUSABLE} onRetry={onRetry} />;
  }
  if (review.findings.length === 0) {
    return (
      <Line tone="muted">
        <LiveLabel model={review.model} />
        Sin temas del precedente para este capítulo
      </Line>
    );
  }
  return <FindingsResult review={review} dispositions={dispositions} onDispose={onDispose} />;
}

function FindingsResult({
  review,
  dispositions,
  onDispose,
}: {
  review: Extract<ChapterReview, { findings: Finding[] }>;
  dispositions: Record<string, Disposition>;
  onDispose: (findingId: string, d: Disposition | null) => void;
}) {
  const status = chapterStatus(review.findings, dispositions);
  const meta =
    review.kind === "live" && status === "sin_observaciones"
      ? { ...CHAPTER_META[status], word: "El agente no vio observaciones en este texto" }
      : CHAPTER_META[status];
  const cards = openable(review.findings);
  return (
    <>
      <Line tone={meta.tone} icon={meta.icon}>
        {review.kind === "live" && <LiveLabel model={review.model} />}
        {meta.word}
      </Line>
      {cards.length > 0 && (
        <ul className="hif-ingreso-cards">
          {cards.map((f) => (
            <FindingCard
              key={f.id}
              finding={f}
              disposition={dispositions[f.id]}
              onDispose={onDispose}
            />
          ))}
        </ul>
      )}
    </>
  );
}
