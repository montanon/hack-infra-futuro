import { answeredCount, type Answers } from "../draft";
import type { Chapter } from "./rounds";

interface Props {
  chapters: Chapter[];
  answers: Answers;
  total: number;
  answered: number;
  /** The chosen chapter's number, or null for all of them. */
  selected: string | null;
  onSelect: (chapter: string | null) => void;
}

function Entry({
  label,
  count,
  current,
  onClick,
}: {
  label: string;
  count: string;
  current: boolean;
  onClick: () => void;
}) {
  return (
    <li>
      <button
        type="button"
        className="icsara__chapter"
        aria-current={current ? "true" : undefined}
        onClick={onClick}
      >
        <span>{label}</span>
        <span className="icsara__count">{count}</span>
      </button>
    </li>
  );
}

/** The ICSARA's chapters, each with how many of its observations are answered. */
export function ChapterNav({ chapters, answers, total, answered, selected, onSelect }: Props) {
  return (
    <nav className="icsara__nav" aria-label="Capítulos del ICSARA">
      <ul>
        <Entry
          label="Todos los capítulos"
          count={`${String(answered)}/${String(total)}`}
          current={selected === null}
          onClick={() => {
            onSelect(null);
          }}
        />
        {chapters.map((c) => (
          <Entry
            key={c.no}
            label={c.label}
            count={`${String(answeredCount(answers, c.ids))}/${String(c.ids.length)}`}
            current={selected === c.no}
            onClick={() => {
              onSelect(c.no);
            }}
          />
        ))}
      </ul>
    </nav>
  );
}
