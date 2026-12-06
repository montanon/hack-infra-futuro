import type { ReactNode } from "react";

export interface FilterChip {
  id: string;
  label: ReactNode;
  /** A number beside the label: how many rows the chip keeps. */
  count?: number;
}

interface FilterChipsProps {
  /** Names the group for screen readers. */
  label: string;
  options: FilterChip[];
  /** The chip that is on. */
  value: string;
  onChange: (id: string) => void;
}

/** A row of chips that filter a list; one is on at a time. */
export function FilterChips({ label, options, value, onChange }: FilterChipsProps) {
  return (
    <div className="hif-chips" role="group" aria-label={label}>
      {options.map((option) => (
        <button
          key={option.id}
          type="button"
          className="hif-chip"
          aria-pressed={option.id === value}
          onClick={() => {
            onChange(option.id);
          }}
        >
          {option.label}
          {option.count !== undefined && (
            <>
              {" "}
              <span className="hif-chip__count">{option.count}</span>
            </>
          )}
        </button>
      ))}
    </div>
  );
}
