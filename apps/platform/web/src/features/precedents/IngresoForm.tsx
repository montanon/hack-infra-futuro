// "Nuevo ingreso" (HIF-246): the titular's DIA draft (it opens prefilled), and the agent reviews
// each field, one after another, with a spinner that turns into ✓, ◐ or ✗. Chapter verdicts are
// the recorded run's, shown only while the text is the one that run read. Filing is simulated:
// the submission lands in localStorage for the evaluador's guide, never in e-SEIA.
import { Button, Heading, Stack, Text, TextArea } from "@hif/web/ui";
import { useEffect, useState } from "react";

import type { FieldReviewProject } from "@/api/precedentes";

import { RunChip } from "./RunChip";
import { useDispositions } from "./dispositions";
import { FieldReview, type FieldView } from "./FieldReview";
import {
  DATOS_KEYS,
  DATOS_REVIEW_MS,
  DATOS_STEPS,
  EMPTY_DATOS,
  chapterReviewMs,
  chapterSteps,
  chapterSummary,
  checkDatum,
  liveChapterReview,
  missingForSubmit,
  normalise,
  pendingAnswers,
  reviewChapter,
  type ChapterReview,
  type Datos,
  type DatosKey,
  type LiveReason,
} from "./fieldReviewLogic";
import { IngresoDatos } from "./IngresoDatos";
import { draftDatos, draftTexts, liveIds, needsLive, type LiveResult } from "./ingresoDraft";
import fixtureJson from "./fixture.json";
import { IngresoSubmit } from "./IngresoSubmit";
import { useSubmission } from "./submission";
import type { Chapter, Finding, PrecedentsFixture, ThemeId } from "./types";
import { prefersReducedMotion, useFieldReview, type ReviewJob } from "./useFieldReview";

import "./ingreso.css";

const FIXTURE = fixtureJson as PrecedentsFixture;

const FOOTER =
  "Revisión automática y voluntaria. No es un acto del SEA ni reemplaza la admisibilidad ni la evaluación.";

const fieldDomId = (id: string) => `hif-ingreso-${id}`;
const chapterLabel = (c: Chapter) => `Cap. ${String(c.number)} · ${c.title}`;

/** A live review of the titular's own text: the findings for that chapter, and the model. */
export type LiveReview = (
  theme: ThemeId,
  text: string,
  project?: FieldReviewProject
) => Promise<{ findings: Finding[]; model: string | null; reason: LiveReason }>;

function liveProject(datos: Datos): FieldReviewProject {
  const project: FieldReviewProject = {};
  const tipologia = datos.tipologia.trim();
  const comuna = datos.comuna.trim();
  if (tipologia !== "") project.tipologia = tipologia;
  if (comuna !== "") project.comuna = comuna;
  if (datos.instrumento === "DIA" || datos.instrumento === "EIA") {
    project.instrumento = datos.instrumento;
  }
  return project;
}

interface IngresoFormProps {
  fixture?: PrecedentsFixture;
  /** When given, an edited chapter is reviewed live instead of showing no verdict. */
  liveReview?: LiveReview;
  /** Leave the map's basemap out (tests); its caption and notes stay. */
  map?: boolean;
}

export function IngresoForm({ fixture = FIXTURE, liveReview, map = true }: IngresoFormProps) {
  // The screen opens on the titular's saved draft: the subject's data and its DIA text.
  const [datos, setDatos] = useState<Datos>(() => draftDatos(fixture));
  const [texts, setTexts] = useState<Partial<Record<ThemeId, string>>>(() => draftTexts(fixture));
  const [sent, setSent] = useState(false);
  const [searched, setSearched] = useState(false);
  const [live, setLive] = useState<Partial<Record<ThemeId, LiveResult>>>({});
  const queue = useFieldReview();
  const { dispositions, dispose } = useDispositions();
  const { submit } = useSubmission();

  const chapters = [...fixture.chapters].sort((a, b) => a.number - b.number);
  const usedCount = fixture.precedents.filter((p) => p.used).length;
  const activeId = queue.active?.id ?? null;

  // Keep the field under review in view while the cascade runs down the form.
  useEffect(() => {
    if (activeId === null) return;
    const el = document.getElementById(fieldDomId(activeId));
    if (typeof el?.scrollIntoView !== "function") return;
    el.scrollIntoView({ block: "center", behavior: prefersReducedMotion() ? "auto" : "smooth" });
  }, [activeId]);

  const datosJob = (key: DatosKey, text: string): ReviewJob => ({
    id: key,
    text,
    durationMs: prefersReducedMotion() ? 0 : DATOS_REVIEW_MS,
    steps: DATOS_STEPS.length,
  });
  const chapterJob = (c: Chapter, text: string): ReviewJob => {
    const job: ReviewJob = {
      id: c.id,
      text,
      durationMs: prefersReducedMotion() ? 0 : chapterReviewMs(c.number),
      steps: chapterSteps(fixture, c.id).length,
    };
    if (liveReview === undefined || !needsLive(reviewChapter(fixture, c.id, text))) return job;
    const previous = live[c.id];
    const project = liveProject(datos);
    const work = async () => {
      let result: LiveResult;
      try {
        result = { text, ...(await liveReview(c.id, text, project)) };
      } catch (e) {
        result = { text, error: e instanceof Error ? e.message : "No se pudo revisar el texto." };
      }
      // Live ids are the precedent's row ids, the same for any text: an answer given to an
      // older text must not hide the topic now that the text changed.
      for (const id of new Set([...liveIds(previous), ...liveIds(result)])) dispose(id, null);
      setLive((l) => ({ ...l, [c.id]: result }));
    };
    return { ...job, work };
  };

  /** The recorded verdict, or the live one for an edited text when the screen has one. */
  const chapterResult = (theme: ThemeId, text: string): ChapterReview => {
    const recorded = reviewChapter(fixture, theme, text);
    const result = live[theme];
    if (liveReview === undefined || !needsLive(recorded) || result?.text !== text) return recorded;
    return "error" in result
      ? { kind: "live_failed", message: result.error }
      : liveChapterReview(result.findings, result.model, result.reason);
  };

  const stepsOf = (id: string): string[] =>
    (DATOS_KEYS as readonly string[]).includes(id)
      ? DATOS_STEPS
      : chapterSteps(fixture, id as ThemeId);

  /** The common part of every field's view: spinner, queue, or not reviewed for this text. */
  const progress = (id: string, current: string): FieldView | null => {
    if (queue.active?.id === id) {
      return { kind: "reviewing", line: stepsOf(id)[queue.active.step] ?? "" };
    }
    if (queue.pending.includes(id)) return { kind: "queued" };
    if (queue.reviewed[id] !== current) return { kind: "idle" };
    return null;
  };
  const datosView = (key: DatosKey): FieldView =>
    progress(key, datos[key]) ?? { kind: "datos", check: checkDatum(key, datos[key]) };
  const chapterView = (theme: ThemeId): FieldView => {
    const text = texts[theme] ?? "";
    if (normalise(text) === "") return { kind: "chapter", review: { kind: "empty" } };
    return progress(theme, text) ?? { kind: "chapter", review: chapterResult(theme, text) };
  };

  const setDatum = (key: DatosKey, value: string) => {
    setDatos((d) => ({ ...d, [key]: value }));
  };
  const blurDatum = (key: DatosKey) => {
    const value = datos[key];
    const changed = queue.reviewed[key] !== value;
    if (changed && (value !== "" || queue.reviewed[key] !== undefined)) {
      queue.enqueue([datosJob(key, value)]);
    }
  };
  const blurChapter = (c: Chapter) => {
    const text = texts[c.id] ?? "";
    if (normalise(text) !== "" && queue.reviewed[c.id] !== text) {
      queue.enqueue([chapterJob(c, text)]);
    }
  };

  const startBlank = () => {
    setDatos(EMPTY_DATOS);
    setTexts({});
    setSearched(false);
  };
  const written = chapters.filter((c) => normalise(texts[c.id] ?? "") !== "").length;
  const draftName = datos.nombre.trim();

  const reviewAll = () => {
    setSearched(true);
    queue.enqueue([
      ...DATOS_KEYS.map((k) => datosJob(k, datos[k])),
      ...chapters
        .filter((c) => normalise(texts[c.id] ?? "") !== "")
        .map((c) => chapterJob(c, texts[c.id] ?? "")),
    ]);
  };

  // Only the findings each chapter shows for its current text gate the filing.
  const pending = pendingAnswers(
    chapters.map((c) => chapterResult(c.id, texts[c.id] ?? "")),
    dispositions
  );
  const missing = missingForSubmit(fixture, {
    datos,
    reviewed: queue.reviewed,
    texts,
    ready: pending === 0,
    pendingAnswers: pending,
  });
  const busy = queue.active !== null || queue.pending.length > 0;

  const file = () => {
    submit({
      submitted_at: new Date().toISOString(),
      project: { ...datos },
      chapters: Object.fromEntries(
        chapters.map((c) => [
          c.id,
          chapterSummary(chapterResult(c.id, texts[c.id] ?? ""), dispositions),
        ])
      ),
      dispositions: { ...dispositions },
    });
    setSent(true);
  };

  const review = (id: string, view: FieldView, onRetry?: () => void) => (
    <div className="hif-ingreso__review" data-field={id}>
      <FieldReview
        view={view}
        dispositions={dispositions}
        onDispose={dispose}
        onRetry={onRetry}
        liveEnabled={liveReview !== undefined}
      />
    </div>
  );

  return (
    <div className="hif-ingreso">
      <Stack gap={8}>
        <Stack gap={2}>
          <Heading level={1} size="xl">
            Borrador de ingreso{draftName === "" ? "" : ` · ${draftName}`}
          </Heading>
          <Text tone="muted" size="sm">
            Guardado hoy · {written} {written === 1 ? "capítulo escrito" : "capítulos escritos"}
          </Text>
          <Text size="lg" prose>
            Escribe tu {fixture.subject.instrument} por capítulos. Antes de presentarla, un agente
            revisa cada campo contra lo que el SEA pidió a proyectos comparables.
          </Text>
        </Stack>

        <IngresoDatos
          fixture={fixture}
          datos={datos}
          key={searched ? "searched" : "idle"}
          searched={searched}
          map={map}
          fieldId={fieldDomId}
          onChange={setDatum}
          onPick={(key, value) => {
            setDatum(key, value);
            queue.enqueue([datosJob(key, value)]);
          }}
          onBlur={blurDatum}
          review={(key) => review(key, datosView(key))}
        />

        <section className="hif-ingreso__section" aria-labelledby="hif-ingreso-contenido">
          <Heading level={2} size="md" id="hif-ingreso-contenido">
            Contenido de la {fixture.subject.instrument}
          </Heading>
          <RunChip fixture={fixture} />
          <Text tone="muted" size="sm">
            Basado en {usedCount}{" "}
            {usedCount === 1 ? "expediente comparable" : "expedientes comparables"} con primer
            ICSARA (RM).
          </Text>
          <div className="hif-ingreso__toolbar">
            <Button variant="primary" onClick={reviewAll} loading={busy}>
              Revisar con el agente
            </Button>
            <Button variant="ghost" onClick={startBlank}>
              Empezar un borrador en blanco
            </Button>
          </div>
          <ol className="hif-ingreso__chapters">
            {chapters.map((c) => {
              const view = chapterView(c.id);
              return (
                <li
                  key={c.id}
                  id={fieldDomId(c.id)}
                  className="hif-ingreso__field"
                  data-active={activeId === c.id}
                >
                  <TextArea
                    label={chapterLabel(c)}
                    rows={5}
                    value={texts[c.id] ?? ""}
                    placeholder="Escribe o pega aquí el texto del capítulo."
                    onChange={(e) => {
                      setTexts((t) => ({ ...t, [c.id]: e.target.value }));
                    }}
                    onBlur={() => {
                      blurChapter(c);
                    }}
                  />
                  {review(c.id, view, () => {
                    queue.enqueue([chapterJob(c, texts[c.id] ?? "")]);
                  })}
                </li>
              );
            })}
          </ol>
          <p className="hif-ingreso__footer">{FOOTER}</p>
        </section>

        <IngresoSubmit sent={sent} missing={missing} onFile={file} />
      </Stack>
    </div>
  );
}
