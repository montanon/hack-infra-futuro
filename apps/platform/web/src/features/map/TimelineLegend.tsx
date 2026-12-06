import { CATEGORY_LABEL, CATEGORY_ORDER } from "@/lib/timelineCategories";
import type { TimelineCategory } from "@/lib/timelineCategories";

interface TimelineLegendProps {
  counts: Partial<Record<TimelineCategory, number>>;
  hidden: ReadonlySet<TimelineCategory>;
  onToggle: (category: TimelineCategory) => void;
}

/** One toggle per category present; the last shown category cannot be hidden. */
export function TimelineLegend({ counts, hidden, onToggle }: TimelineLegendProps) {
  const present = CATEGORY_ORDER.filter((c) => (counts[c] ?? 0) > 0);
  const shown = present.filter((c) => !hidden.has(c));
  return (
    <div role="group" aria-label="Categorías" className="expediente-timeline__legend">
      {present.map((category) => {
        const pressed = !hidden.has(category);
        return (
          <button
            key={category}
            type="button"
            className="expediente-timeline__legend-item"
            data-category={category}
            aria-pressed={pressed}
            disabled={pressed && shown.length === 1}
            onClick={() => {
              onToggle(category);
            }}
          >
            <span className="expediente-timeline__swatch" aria-hidden="true" />
            {CATEGORY_LABEL[category]} ({String(counts[category] ?? 0)})
          </button>
        );
      })}
    </div>
  );
}
