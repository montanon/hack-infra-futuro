import { EmptyState } from "./EmptyState";

/**
 * One etapa of a timeline: a name, the day it started and the day it ended, and its round
 * when the etapa repeats (a second ICSARA round is another entry, never merged into the
 * first). Dates are ISO `YYYY-MM-DD`; `null` is unknown and renders "sin dato", never a
 * placeholder year. An `open` etapa is still running: it renders "en curso" and its days
 * count up to today.
 */
export interface TimelineEvent {
  etapa: string;
  start: string | null;
  end: string | null;
  open?: boolean;
  round?: number | null;
}

interface TimelineProps {
  events: TimelineEvent[];
  /** Names the list for screen readers. */
  caption?: string;
  /**
   * What "today" is for an open etapa's day count, ISO `YYYY-MM-DD`. Optional so a caller
   * that renders the past never thinks about it; a test passes it to stay deterministic.
   */
  today?: string;
}

const MS_PER_DAY = 86_400_000;

// Date-only strings parse as UTC midnight; keeping the arithmetic in UTC means the day count
// never depends on the reader's timezone (Chile is always behind UTC).
function parseDay(iso: string): number {
  return Date.parse(`${iso}T00:00:00Z`);
}

function daysBetween(from: string, to: string): number {
  return Math.round((parseDay(to) - parseDay(from)) / MS_PER_DAY);
}

function daysLabel(days: number): string {
  return days === 1 ? "1 día" : `${String(days)} días`;
}

function todayIso(): string {
  return new Date().toISOString().slice(0, 10);
}

function endLabel(event: TimelineEvent): string {
  if (event.open === true) return "en curso";
  return event.end ?? "sin dato";
}

// Days need a start and a horizon: the end when closed, today while open. Without a start
// there is nothing honest to count.
function eventDays(event: TimelineEvent, today: string): number | null {
  if (event.start === null) return null;
  if (event.open === true) return daysBetween(event.start, today);
  if (event.end === null) return null;
  return daysBetween(event.start, event.end);
}

function Entry({ event, today }: { event: TimelineEvent; today: string }) {
  const days = eventDays(event, today);
  return (
    <li className="hif-timeline__entry" data-open={event.open === true ? true : undefined}>
      <span className="hif-timeline__dot" aria-hidden="true" />
      <div className="hif-timeline__body">
        <p className="hif-timeline__etapa">
          {event.etapa}
          {event.round !== null && event.round !== undefined && (
            <span className="hif-timeline__round">ronda {event.round}</span>
          )}
        </p>
        <p className="hif-timeline__dates">
          {event.start ?? "sin dato"} → {endLabel(event)}
        </p>
        <p className="hif-timeline__days">{days === null ? "sin dato" : daysLabel(days)}</p>
      </div>
    </li>
  );
}

/**
 * A project's timeline: one entry per event, in the order given, each with its days. Repeated
 * etapas stay separate entries; an empty list is a named empty state, never a bare nothing.
 * Props only — no data of its own (HIF-79; lives in the shared ui package since HIF-72).
 */
export function Timeline({ events, caption = "Línea de tiempo", today }: TimelineProps) {
  if (events.length === 0) return <EmptyState title="Sin eventos en la línea de tiempo" />;
  const horizon = today ?? todayIso();
  return (
    <ol className="hif-timeline" aria-label={caption}>
      {events.map((event, index) => (
        <Entry key={index} event={event} today={horizon} />
      ))}
    </ol>
  );
}
