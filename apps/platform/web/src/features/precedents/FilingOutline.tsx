// The DIA as a living outline: the 11 ICSARA chapters, read one by one by the agent. In titular
// mode a "foco" steps down the chapters while the playback runs; each read chapter fills with
// labelled counts and its findings rise in as margin notes. In evaluador mode everything is
// visible at once, chapters and notes ordered by precedent frequency (`weight`), read-only.
import { useEffect, useRef, useState } from "react";

import { Badge, FilterChips } from "@hif/web/ui";

import type { Disposition } from "./dispositions";
import { MarginNote, StatusIcon, type OutlineMode } from "./MarginNote";
import type { Chapter, CoverageStatus, Finding, PrecedentsFixture, ThemeId } from "./types";
import type { Playback } from "./usePlayback";

import "./precedents.css";

type Filter = "no_encontrado" | "parcial" | "todas";

const STATUS_ORDER: readonly CoverageStatus[] = ["cubierto", "parcial", "no_encontrado"];

// Titular notes put what the agent did not find first; ties go to the heavier precedent row.
const STATUS_RANK: Record<CoverageStatus, number> = { no_encontrado: 0, parcial: 1, cubierto: 2 };

const COUNT_WORDS: Record<CoverageStatus, [string, string]> = {
  cubierto: ["cubierta", "cubiertas"],
  parcial: ["parcial", "parciales"],
  no_encontrado: ["no encontrada", "no encontradas"],
};

/** Unanswered notes a chapter shows before "Ver n más"; answered ones are one line and stay. */
const NOTE_CAP = 3;

type StatusCounts = Record<CoverageStatus, number>;

function countByStatus(findings: readonly Finding[]): StatusCounts {
  const counts: StatusCounts = { cubierto: 0, parcial: 0, no_encontrado: 0 };
  for (const finding of findings) counts[finding.status] += 1;
  return counts;
}

/** "9 cubiertas", "1 parcial": the count with its word, never a colour alone. */
const countLabel = (status: CoverageStatus, n: number) =>
  `${String(n)} ${COUNT_WORDS[status][n === 1 ? 0 : 1]}`;

const totalWeight = (findings: readonly Finding[]) =>
  findings.reduce((sum, finding) => sum + finding.weight, 0);

function byTheme(findings: readonly Finding[]): Map<ThemeId, Finding[]> {
  const map = new Map<ThemeId, Finding[]>();
  for (const finding of findings) {
    const list = map.get(finding.theme) ?? [];
    list.push(finding);
    map.set(finding.theme, list);
  }
  return map;
}

interface FilingOutlineProps {
  fixture: PrecedentsFixture;
  /** Drives the foco and what is revealed; the evaluador's outline ignores it. */
  playback?: Playback;
  mode: OutlineMode;
  dispositions: Record<string, Disposition>;
  onDispose?: (findingId: string, d: Disposition | null) => void;
}

export function FilingOutline({
  fixture,
  playback,
  mode,
  dispositions,
  onDispose,
}: FilingOutlineProps) {
  const [filter, setFilter] = useState<Filter>("todas");
  const [expanded, setExpanded] = useState<ReadonlySet<ThemeId>>(new Set());
  const toggleExpanded = (id: ThemeId) => {
    setExpanded((prev) => {
      const next = new Set(prev);
      if (!next.delete(id)) next.add(id);
      return next;
    });
  };
  const evaluador = mode === "evaluador";
  // The playback still running, if any: the evaluador and a finished replay show everything.
  const live = !evaluador && playback !== undefined && !playback.done ? playback : null;
  const done = live === null;
  const grouped = byTheme(fixture.findings);
  const findingsOf = (chapter: Chapter) => grouped.get(chapter.id) ?? [];

  const chapters = evaluador
    ? [...fixture.chapters].sort(
        (a, b) => totalWeight(findingsOf(b)) - totalWeight(findingsOf(a)) || a.number - b.number
      )
    : fixture.chapters;

  const isRead = (id: ThemeId) => live === null || live.readThemes.has(id);
  const focus = live === null ? null : live.focusTheme;
  const listRef = useRef<HTMLOListElement>(null);
  // Keep the chapter under the agent's foco in view while it reads.
  useEffect(() => {
    if (focus === null) return;
    const row = listRef.current?.querySelector<HTMLElement>('[data-focus="true"]');
    if (typeof row?.scrollIntoView !== "function") return;
    const still =
      typeof window.matchMedia === "function" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    row.scrollIntoView({ block: "center", behavior: still ? "auto" : "smooth" });
  }, [focus]);

  const totals = countByStatus(fixture.findings);
  const chips = [
    { id: "no_encontrado", label: "No encontrado", count: totals.no_encontrado },
    { id: "parcial", label: "Parcial", count: totals.parcial },
    { id: "todas", label: "Todas", count: fixture.findings.length },
  ];

  const sortNotes = (list: readonly Finding[]) =>
    [...list].sort((a, b) =>
      evaluador
        ? b.weight - a.weight
        : STATUS_RANK[a.status] - STATUS_RANK[b.status] || b.weight - a.weight
    );
  const keep = (finding: Finding) => evaluador || filter === "todas" || finding.status === filter;
  // The titular's outline stays short: up to NOTE_CAP unanswered notes per chapter, the rest
  // behind a toggle. Answering a note collapses it and lets the next one in.
  const capped = (list: readonly Finding[]) => {
    if (evaluador) return list;
    let open = 0;
    const shown = list.filter((f) => {
      if (dispositions[f.id] !== undefined) return true;
      open += 1;
      return open <= NOTE_CAP;
    });
    return shown;
  };

  return (
    <section
      className="hif-outline"
      data-mode={mode}
      aria-labelledby="hif-outline-title"
      aria-busy={!done || undefined}
    >
      <header className="hif-outline__header">
        <h2 id="hif-outline-title" className="hif-outline__title">
          {evaluador
            ? "Temas frecuentes en expedientes comparables"
            : "Tu DIA, capítulo por capítulo"}
        </h2>
        {!evaluador && (
          <FilterChips
            label="Filtrar hallazgos"
            options={chips}
            value={filter}
            onChange={(id) => {
              if (id === "no_encontrado" || id === "parcial" || id === "todas") setFilter(id);
            }}
          />
        )}
      </header>

      <ol className="hif-outline__chapters" ref={listRef}>
        {chapters.map((chapter) => {
          const all = findingsOf(chapter);
          const read = isRead(chapter.id);
          const counts = countByStatus(all);
          const kept = read ? sortNotes(all).filter(keep) : [];
          const short = capped(kept);
          const open = expanded.has(chapter.id);
          const notes = open ? kept : short;
          const extra = kept.length - short.length;
          return (
            <li
              key={chapter.id}
              className="hif-outline__chapter"
              data-read={read}
              data-focus={focus === chapter.id}
              aria-current={focus === chapter.id ? "step" : undefined}
            >
              <div className="hif-outline__row">
                <h3 className="hif-outline__chapter-title">
                  Cap. {chapter.number} · {chapter.title}
                </h3>
                {focus === chapter.id && (
                  <Badge tone="brand" dot="pulse">
                    Foco del agente
                  </Badge>
                )}
              </div>

              <ChapterCounts counts={counts} read={read} total={all.length} />

              {read && all.length === 0 && (
                <p className="hif-outline__empty">Sin solicitudes comparables</p>
              )}
              {notes.length > 0 && (
                <ul className="hif-outline__notes">
                  {notes.map((finding) => (
                    <MarginNote
                      key={finding.id}
                      finding={finding}
                      mode={mode}
                      disposition={dispositions[finding.id]}
                      actionable={!evaluador && done}
                      onDispose={evaluador ? undefined : onDispose}
                    />
                  ))}
                </ul>
              )}
              {extra > 0 && (
                <button
                  type="button"
                  className="hif-outline__more"
                  aria-expanded={open}
                  onClick={() => {
                    toggleExpanded(chapter.id);
                  }}
                >
                  {open ? "Ver menos" : `Ver ${String(extra)} más`}
                </button>
              )}
            </li>
          );
        })}
      </ol>
    </section>
  );
}

function ChapterCounts({
  counts,
  read,
  total,
}: {
  counts: StatusCounts;
  read: boolean;
  total: number;
}) {
  if (total === 0) {
    return read ? null : (
      <p className="hif-outline__legend hif-outline__legend--pending">Por leer</p>
    );
  }
  return (
    <div className="hif-outline__counts">
      <div className="hif-outline__bar" aria-hidden="true">
        {STATUS_ORDER.map((status) => (
          <span
            key={status}
            className="hif-outline__segment"
            data-status={status}
            style={{ flexGrow: read ? counts[status] : 0 }}
          />
        ))}
      </div>
      {read ? (
        <p className="hif-outline__legend">
          {STATUS_ORDER.map((status, i) => (
            <span key={status} className="hif-outline__count" data-status={status}>
              {i > 0 && <span aria-hidden="true"> · </span>}
              <StatusIcon status={status} /> {countLabel(status, counts[status])}
            </span>
          ))}
        </p>
      ) : (
        <p className="hif-outline__legend hif-outline__legend--pending">Por leer</p>
      )}
    </div>
  );
}
