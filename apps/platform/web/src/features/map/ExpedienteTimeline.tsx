import { useEffect, useMemo, useRef, useState } from "react";
import type { KeyboardEvent } from "react";

import { Button } from "@hif/web/ui";

import type { ExpedienteFicha } from "./data";
import { TimelineLegend } from "./TimelineLegend";
import { CATEGORY_LABEL, categorize } from "@/lib/timelineCategories";
import type { TimelineCategory } from "@/lib/timelineCategories";
import "./expediente-timeline.css";

type TimelineRecord = ExpedienteFicha["records"][number];

interface DatedRecord {
  record: TimelineRecord;
  key: string;
  time: number;
  category: TimelineCategory;
}

const MARKER_SLOT_PX = 28;
const MIN_TRACK_PX = 360;
const STACK_GAP_PX = 16;
const ROW_HEIGHT_PX = 14;
const MAX_ROWS = 4;
const DAY_MS = 86_400_000;
const TWO_YEARS_MS = 2 * 365 * DAY_MS;

const recordKey = (r: TimelineRecord) => `${r.date ?? ""}|${r.kind}|${r.title}|${r.url ?? ""}`;

function parseIso(date: string): number {
  const [y, m, d] = date.split("-").map(Number);
  return Date.UTC(y ?? 1970, (m ?? 1) - 1, d ?? 1);
}

function formatDate(time: number): string {
  return new Date(time)
    .toLocaleDateString("es-CL", {
      day: "numeric",
      month: "short",
      year: "numeric",
      timeZone: "UTC",
    })
    .replace(/\./g, "");
}

function splitRecords(records: TimelineRecord[]) {
  const dated: DatedRecord[] = [];
  const undated: TimelineRecord[] = [];
  records.forEach((record) => {
    if (record.date === null || Number.isNaN(parseIso(record.date))) {
      undated.push(record);
    } else {
      dated.push({
        record,
        key: recordKey(record),
        time: parseIso(record.date),
        category: categorize(record.kind),
      });
    }
  });
  dated.sort((a, b) => a.time - b.time);
  return { dated, undated };
}

interface Tick {
  label: string;
  fraction: number;
}

/** Year ticks, or month ticks when the span is under about two years. */
function buildTicks(min: number, max: number): Tick[] {
  const span = max - min;
  if (span === 0) return [];
  const fraction = (t: number) => (t - min) / span;
  const ticks: Tick[] = [];
  const first = new Date(min);
  if (span >= TWO_YEARS_MS) {
    for (let y = first.getUTCFullYear() + 1; Date.UTC(y, 0, 1) <= max; y += 1) {
      ticks.push({ label: String(y), fraction: fraction(Date.UTC(y, 0, 1)) });
    }
    return ticks;
  }
  const startMonth = first.getUTCFullYear() * 12 + first.getUTCMonth() + 1;
  for (let n = startMonth; ; n += 1) {
    const t = Date.UTC(Math.floor(n / 12), n % 12, 1);
    if (t > max) break;
    const label = new Date(t)
      .toLocaleDateString("es-CL", { month: "short", year: "2-digit", timeZone: "UTC" })
      .replace(/\./g, "");
    ticks.push({ label, fraction: fraction(t) });
  }
  return ticks;
}

/** Spread nearby markers over a few rows so they do not overlap; rows are reused after MAX_ROWS. */
function assignRows(fractions: number[], trackPx: number): number[] {
  const lastX: number[] = [];
  return fractions.map((f) => {
    const x = f * trackPx;
    let row = lastX.findIndex((last) => x - last >= STACK_GAP_PX);
    if (row === -1) {
      row = lastX.length < MAX_ROWS ? lastX.length : lastX.indexOf(Math.min(...lastX));
    }
    lastX[row] = x;
    return row;
  });
}

function UndatedList({ records }: { records: TimelineRecord[] }) {
  if (records.length === 0) return null;
  return (
    <details className="expediente-timeline__undated">
      <summary>
        {String(records.length)}{" "}
        {records.length === 1 ? "documento sin fecha" : "documentos sin fecha"}
      </summary>
      <ul>
        {records.map((r, i) => (
          <li key={`${recordKey(r)}-${String(i)}`}>
            {r.kind} · {r.title}
            {r.url !== null ? (
              <>
                {" "}
                <a href={r.url} target="_blank" rel="noreferrer">
                  Ver documento
                </a>
              </>
            ) : null}
          </li>
        ))}
      </ul>
    </details>
  );
}

export function ExpedienteTimeline({ records }: { records: TimelineRecord[] }) {
  const { dated: allDated, undated } = useMemo(() => splitRecords(records), [records]);
  const [selectedKey, setSelectedKey] = useState<string | null>(null);
  const [hiddenState, setHiddenState] = useState<ReadonlySet<TimelineCategory>>(new Set());
  const markerRefs = useRef(new Map<string, HTMLButtonElement>());

  const counts = useMemo(() => {
    const c: Partial<Record<TimelineCategory, number>> = {};
    allDated.forEach((d) => {
      c[d.category] = (c[d.category] ?? 0) + 1;
    });
    return c;
  }, [allDated]);
  // Never hide everything: if the data changed so that all present categories are hidden, show all.
  const hidden = useMemo(() => {
    const active = new Set([...hiddenState].filter((c) => (counts[c] ?? 0) > 0));
    return active.size >= Object.keys(counts).length ? new Set<TimelineCategory>() : active;
  }, [hiddenState, counts]);
  const dated = useMemo(() => allDated.filter((d) => !hidden.has(d.category)), [allDated, hidden]);

  // Selection is tracked by a stable key: records grow while a fetch runs.
  const found = dated.findIndex((d) => d.key === selectedKey);
  const index = found === -1 ? 0 : found;
  const selected = dated[index];
  const currentKey = selected?.key;

  useEffect(() => {
    if (currentKey === undefined) return;
    const el: { scrollIntoView?: HTMLElement["scrollIntoView"] } | undefined =
      markerRefs.current.get(currentKey);
    // jsdom has no scrollIntoView.
    el?.scrollIntoView?.({ inline: "center", block: "nearest" });
  }, [currentKey]);

  if (selected === undefined) {
    return <UndatedList records={undated} />;
  }

  const toggleCategory = (category: TimelineCategory) => {
    const next = new Set(hidden);
    if (next.has(category)) next.delete(category);
    else next.add(category);
    setHiddenState(next);
    // If the selected event is hidden now, jump to the nearest visible one in time.
    if (!next.has(selected.category)) return;
    let nearest: DatedRecord | undefined;
    allDated.forEach((d) => {
      if (next.has(d.category)) return;
      if (
        nearest === undefined ||
        Math.abs(d.time - selected.time) < Math.abs(nearest.time - selected.time)
      ) {
        nearest = d;
      }
    });
    if (nearest !== undefined) setSelectedKey(nearest.key);
  };

  const min = allDated[0]?.time ?? selected.time;
  const max = allDated[allDated.length - 1]?.time ?? selected.time;
  const span = max - min;
  const fractions = dated.map((d) => (span === 0 ? 0.5 : (d.time - min) / span));
  const trackPx = Math.max(MIN_TRACK_PX, allDated.length * MARKER_SLOT_PX);
  const rows = assignRows(fractions, trackPx);
  const ticks = buildTicks(min, max);

  const select = (i: number) => {
    const target = dated[Math.min(Math.max(i, 0), dated.length - 1)];
    if (target !== undefined) setSelectedKey(target.key);
  };
  const onKeyDown = (event: KeyboardEvent<HTMLElement>) => {
    if (event.key === "ArrowLeft") {
      event.preventDefault();
      select(index - 1);
    } else if (event.key === "ArrowRight") {
      event.preventDefault();
      select(index + 1);
    }
  };

  const { record } = selected;
  return (
    <div
      className="expediente-timeline"
      role="region"
      aria-label="Línea de tiempo del expediente"
      tabIndex={0}
      onKeyDown={onKeyDown}
    >
      <article className="expediente-timeline__card" aria-live="polite">
        <p className="expediente-timeline__meta">
          <time dateTime={record.date ?? undefined}>{formatDate(selected.time)}</time>
          {" · "}
          <span>{record.kind}</span>
        </p>
        <p className="expediente-timeline__badge-row">
          <span className="expediente-timeline__badge" data-category={selected.category}>
            {CATEGORY_LABEL[selected.category]}
          </span>
        </p>
        <p className="expediente-timeline__title">{record.title}</p>
        {record.url !== null ? (
          <a href={record.url} target="_blank" rel="noreferrer">
            Ver documento
          </a>
        ) : null}
        <div className="expediente-timeline__nav">
          <Button
            size="sm"
            variant="secondary"
            disabled={index === 0}
            leading={<span aria-hidden="true">‹</span>}
            onClick={() => {
              select(index - 1);
            }}
          >
            Anterior
          </Button>
          <span className="expediente-timeline__position">
            {String(index + 1)} de {String(dated.length)}
          </span>
          <Button
            size="sm"
            variant="secondary"
            disabled={index === dated.length - 1}
            trailing={<span aria-hidden="true">›</span>}
            onClick={() => {
              select(index + 1);
            }}
          >
            Siguiente
          </Button>
        </div>
      </article>
      <div className="expediente-timeline__scroller">
        <div
          className="expediente-timeline__track"
          style={{ width: `max(100%, ${String(trackPx)}px)` }}
        >
          <div className="expediente-timeline__line" aria-hidden="true" />
          <ol aria-label="Eje de tiempo del expediente" className="expediente-timeline__markers">
            {dated.map((d, i) => (
              <li
                key={`${d.key}-${String(i)}`}
                className="expediente-timeline__marker-item"
                style={{
                  left: `${String((fractions[i] ?? 0) * 100)}%`,
                  top: `${String((rows[i] ?? 0) * ROW_HEIGHT_PX)}px`,
                }}
              >
                <button
                  type="button"
                  className="expediente-timeline__marker"
                  data-category={d.category}
                  aria-label={`${formatDate(d.time)} · ${d.record.kind} · ${CATEGORY_LABEL[d.category]}`}
                  aria-current={i === index ? "true" : undefined}
                  ref={(el) => {
                    if (el === null) markerRefs.current.delete(d.key);
                    else markerRefs.current.set(d.key, el);
                  }}
                  onClick={() => {
                    setSelectedKey(d.key);
                  }}
                >
                  <span className="expediente-timeline__dot" />
                </button>
              </li>
            ))}
          </ol>
          <div className="expediente-timeline__ticks" aria-hidden="true">
            {ticks.map((t) => (
              <span
                key={t.label + String(t.fraction)}
                className="expediente-timeline__tick"
                style={{ left: `${String(t.fraction * 100)}%` }}
              >
                {t.label}
              </span>
            ))}
          </div>
        </div>
      </div>
      <TimelineLegend counts={counts} hidden={hidden} onToggle={toggleCategory} />
      <UndatedList records={undated} />
    </div>
  );
}
