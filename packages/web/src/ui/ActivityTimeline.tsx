import { useId, useState, type ReactNode } from "react";

import { isShown } from "./cx";
import { EmptyState } from "./EmptyState";

/** One thing that happened. `date` is already formatted; `dateTime` is its ISO for <time>. */
export interface ActivityEntry {
  id: string;
  title: ReactNode;
  date?: ReactNode;
  dateTime?: string;
  /** A quiet line under the title: who acted, the legal source. */
  meta?: ReactNode;
  /** Placed at the entry's end: a chip, a small button. */
  aside?: ReactNode;
}

export interface ActivityGroup {
  /** A heading over the group ("ICSARA y Adenda"); leave out for one flat list. */
  title?: ReactNode;
  items: ActivityEntry[];
}

interface ActivityTimelineProps {
  /** Names the list for screen readers. */
  label: string;
  groups: ActivityGroup[];
  /** Show at most this many entries per group, with "Ver los N pasos" to open the rest. */
  collapseAfter?: number;
  /** What the empty state says when there are no entries at all. */
  empty?: ReactNode;
}

function Entry({ entry }: { entry: ActivityEntry }) {
  return (
    <li className="hif-activity__entry">
      <span className="hif-activity__dot" aria-hidden="true" />
      <div className="hif-activity__body">
        <p className="hif-activity__title">{entry.title}</p>
        {isShown(entry.date) && (
          <time className="hif-activity__date" dateTime={entry.dateTime}>
            {entry.date}
          </time>
        )}
        {isShown(entry.meta) && <p className="hif-activity__meta">{entry.meta}</p>}
      </div>
      {isShown(entry.aside) && <div className="hif-activity__aside">{entry.aside}</div>}
    </li>
  );
}

function Group({
  group,
  label,
  collapseAfter,
}: {
  group: ActivityGroup;
  label: string;
  collapseAfter: number | undefined;
}) {
  const [open, setOpen] = useState(false);
  const headingId = useId();
  const titled = isShown(group.title);
  const folds = collapseAfter !== undefined && group.items.length > collapseAfter;
  const shown = folds && !open ? group.items.slice(0, collapseAfter) : group.items;
  return (
    <section className="hif-activity__group">
      {titled && (
        <h3 className="hif-activity__heading" id={headingId}>
          {group.title}
        </h3>
      )}
      <ol
        className="hif-activity__list"
        aria-label={titled ? undefined : label}
        aria-labelledby={titled ? headingId : undefined}
      >
        {shown.map((entry) => (
          <Entry key={entry.id} entry={entry} />
        ))}
      </ol>
      {folds && (
        <button
          type="button"
          className="hif-activity__more"
          aria-expanded={open}
          onClick={() => {
            setOpen(!open);
          }}
        >
          {open ? "Ver menos" : `Ver los ${String(group.items.length)} pasos`}
        </button>
      )}
    </section>
  );
}

/**
 * A vertical list of what happened, under optional group headings, in the order given. The
 * kit's `Timeline` is a different thing: etapas as spans of days.
 */
export function ActivityTimeline({
  label,
  groups,
  collapseAfter,
  empty = "Aún no hay nada en la historia",
}: ActivityTimelineProps) {
  const filled = groups.filter((group) => group.items.length > 0);
  if (filled.length === 0) return <EmptyState title={empty} />;
  return (
    <div className="hif-activity">
      {filled.map((group, index) => (
        <Group key={index} group={group} label={label} collapseAfter={collapseAfter} />
      ))}
    </div>
  );
}
