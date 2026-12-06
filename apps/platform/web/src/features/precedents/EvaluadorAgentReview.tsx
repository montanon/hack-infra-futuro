// "Revisar con el agente" in the Guía de revisión (HIF-257): the same per-chapter cascade as the
// titular's Nuevo ingreso (useFieldReview), over the recorded run's findings, then one proposed
// ICSARA observation per open topic. The evaluador includes, edits or discards each; the order
// follows precedent weight and never the titular's answers, which show only as a muted line.
import { useState } from "react";

import { Button, Spinner, TextArea } from "@hif/web/ui";

import type { Disposition } from "./dispositions";
import { chapterReviewMs, chapterSteps, usedPrecedentName } from "./fieldReviewLogic";
import {
  draftChapters,
  draftClipboardText,
  draftText,
  saveEdit,
  withState,
  includedCount,
  useDraftChoices,
  type DraftChoice,
} from "./icsaraDraft";
import type { Submission } from "./submission";
import type { Finding, PrecedentsFixture } from "./types";
import { prefersReducedMotion, useFieldReview } from "./useFieldReview";

import "./agent-review.css";

const DECLARED: Record<Disposition, string> = { revisado: "Lo corrigió", descartado: "No aplica" };

function verdict(findings: Finding[]): { icon: string; word: string; status: string } {
  if (findings.some((f) => f.status === "no_encontrado"))
    return { icon: "✗", word: "Temas no encontrados", status: "no_encontrado" };
  if (findings.some((f) => f.status === "parcial"))
    return { icon: "◐", word: "Temas parciales", status: "parcial" };
  return { icon: "✓", word: "Sin temas abiertos", status: "cubierto" };
}

interface CardProps {
  finding: Finding;
  choice: DraftChoice | undefined;
  declared: Disposition | undefined;
  onChoose: (choice: DraftChoice | null) => void;
}

interface ActionsProps {
  text: string;
  choice: DraftChoice | undefined;
  editing: string | null;
  setEditing: (text: string | null) => void;
  onChoose: (choice: DraftChoice | null) => void;
}

/** Guardar while editing; otherwise Incluir (or Incluida + Deshacer), Editar and Descartar. */
function CardActions({ text, choice, editing, setEditing, onChoose }: ActionsProps) {
  const included = choice?.state === "incluida";
  return (
    <div className="hif-agent-review__actions">
      {editing !== null ? (
        <Button
          size="sm"
          variant="primary"
          onClick={() => {
            onChoose(saveEdit(choice, editing));
            setEditing(null);
          }}
        >
          Guardar
        </Button>
      ) : included ? (
        <>
          <span className="hif-agent-review__included">
            <span aria-hidden="true">✓</span> Incluida
          </span>
          <Button
            size="sm"
            variant="ghost"
            onClick={() => {
              onChoose(withState(choice, "pendiente"));
            }}
          >
            Deshacer
          </Button>
        </>
      ) : (
        <Button
          size="sm"
          variant="primary"
          onClick={() => {
            onChoose({ ...choice, state: "incluida" });
          }}
        >
          Incluir en el ICSARA
        </Button>
      )}
      {editing === null && (
        <Button
          size="sm"
          variant="secondary"
          onClick={() => {
            setEditing(text);
          }}
        >
          Editar
        </Button>
      )}
      {!included && editing === null && (
        <Button
          size="sm"
          variant="ghost"
          onClick={() => {
            onChoose(withState(choice, "descartada"));
          }}
        >
          Descartar
        </Button>
      )}
    </div>
  );
}

function DraftCard({ finding, choice, declared, onChoose }: CardProps) {
  const [editing, setEditing] = useState<string | null>(null);
  const text = draftText(finding, choice);
  const included = choice?.state === "incluida";
  if (choice?.state === "descartada") {
    return (
      <li className="hif-agent-review__card" data-state="descartada">
        <span className="hif-agent-review__muted">Descartada: {text}</span>
        <Button
          size="sm"
          variant="ghost"
          onClick={() => {
            onChoose(withState(choice, "pendiente"));
          }}
        >
          Deshacer
        </Button>
      </li>
    );
  }
  return (
    <li className="hif-agent-review__card" data-state={included ? "incluida" : "propuesta"}>
      <span className="hif-agent-review__label">Observación propuesta para el ICSARA</span>
      {editing === null ? (
        <p className="hif-agent-review__draft">{text}</p>
      ) : (
        <TextArea
          label="Texto de la observación"
          rows={4}
          value={editing}
          onChange={(e) => {
            setEditing(e.target.value);
          }}
        />
      )}
      <details className="hif-agent-review__base">
        <summary>Base: lo que el SEA pidió a {finding.precedent.project} (extracto)</summary>
        <blockquote>{finding.precedent.quote}</blockquote>
      </details>
      {declared !== undefined && (
        <span className="hif-agent-review__muted">
          Declarado por el titular (no verificado): {DECLARED[declared]}
        </span>
      )}
      <CardActions
        text={text}
        choice={choice}
        editing={editing}
        setEditing={setEditing}
        onChoose={onChoose}
      />
    </li>
  );
}

interface Props {
  fixture: PrecedentsFixture;
  submission: Submission;
}

export function EvaluadorAgentReview({ fixture, submission }: Props) {
  const queue = useFieldReview();
  const { choices, choose } = useDraftChoices();
  const [started, setStarted] = useState(false);
  const [copied, setCopied] = useState<"no" | "si" | "error">("no");
  const chapters = draftChapters(fixture);
  const n = includedCount(chapters, choices);
  const precedent = usedPrecedentName(fixture);

  const run = () => {
    setStarted(true);
    queue.enqueue(
      chapters.map(({ chapter }) => ({
        id: chapter.id,
        text: chapter.id,
        durationMs: prefersReducedMotion() ? 0 : chapterReviewMs(chapter.number),
        steps: chapterSteps(fixture, chapter.id).length,
      }))
    );
  };

  const copy = () => {
    const clip = typeof navigator === "undefined" ? undefined : navigator.clipboard;
    if (clip === undefined) return;
    clip.writeText(draftClipboardText(chapters, choices)).then(
      () => {
        setCopied("si");
      },
      () => {
        setCopied("error");
      }
    );
  };

  return (
    <section className="hif-agent-review" aria-label="Revisión del agente">
      <Button variant="primary" onClick={run} loading={queue.active !== null}>
        Revisar con el agente
      </Button>
      {started && (
        <ol className="hif-agent-review__chapters">
          {chapters.map(({ chapter, findings }) => {
            const all = fixture.findings.filter((f) => f.theme === chapter.id);
            const active = queue.active?.id === chapter.id;
            const done = queue.reviewed[chapter.id] !== undefined;
            const v = verdict(all);
            return (
              <li key={chapter.id} className="hif-agent-review__chapter" data-chapter={chapter.id}>
                <div className="hif-agent-review__head">
                  <strong>
                    Cap. {chapter.number} · {chapter.title}
                  </strong>
                  {active && (
                    <span className="hif-agent-review__muted">
                      <Spinner /> {chapterSteps(fixture, chapter.id)[queue.active?.step ?? 0]}
                    </span>
                  )}
                  {done && (
                    <span className="hif-agent-review__status" data-status={v.status}>
                      <span aria-hidden="true">{v.icon}</span> {v.word}
                    </span>
                  )}
                  {!active && !done && <span className="hif-agent-review__muted">En espera</span>}
                </div>
                {done && findings.length > 0 && (
                  <ul className="hif-agent-review__cards">
                    {findings.map((f) => (
                      <DraftCard
                        key={f.id}
                        finding={f}
                        choice={choices[f.id]}
                        declared={submission.dispositions[f.id]}
                        onChoose={(c) => {
                          choose(f.id, c);
                          setCopied("no");
                        }}
                      />
                    ))}
                  </ul>
                )}
              </li>
            );
          })}
        </ol>
      )}
      {started && (
        <div className="hif-agent-review__summary" role="region" aria-label="Borrador del ICSARA">
          <span>
            {n} {n === 1 ? "observación incluida" : "observaciones incluidas"} en el borrador del
            ICSARA
          </span>
          <Button size="sm" variant="secondary" onClick={copy} disabled={n === 0}>
            {copied === "si"
              ? "Copiado"
              : copied === "error"
                ? "No se pudo copiar"
                : "Copiar borrador del ICSARA"}
          </Button>
          <span className="hif-agent-review__muted">
            Borrador propuesto por un agente a partir de lo que el SEA pidió a {precedent}. No es un
            acto del SEA hasta que el evaluador lo emite.
          </span>
        </div>
      )}
    </section>
  );
}
