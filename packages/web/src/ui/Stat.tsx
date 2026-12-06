import { useId, type ReactNode } from "react";

import type { Tone } from "./cx";

interface StatProps {
  label: ReactNode;
  /** Already formatted for reading: "29.368", "84 días". */
  value: ReactNode;
  hint?: ReactNode;
  tone?: Tone;
}

/** A labelled number: the figures a screen leads with. */
export function Stat({ label, value, hint, tone = "neutral" }: StatProps) {
  const id = useId();
  return (
    <div className="hif-stat" role="group" aria-labelledby={id} data-tone={tone}>
      <p id={id} className="hif-stat__label">
        {label}
      </p>
      <p className="hif-stat__value">{value}</p>
      {hint !== undefined && <p className="hif-stat__hint">{hint}</p>}
    </div>
  );
}
