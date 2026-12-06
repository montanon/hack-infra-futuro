import type { ReactNode } from "react";

import type { Tone } from "./cx";

interface BadgeProps {
  tone?: Tone;
  /** A coloured dot before the text; `pulse` makes it breathe, for a live status. */
  dot?: boolean | "pulse";
  children: ReactNode;
}

export function Badge({ tone = "neutral", dot = false, children }: BadgeProps) {
  return (
    <span className="hif-badge" data-tone={tone} data-pulse={dot === "pulse"}>
      {dot !== false && <span className="hif-badge__dot" aria-hidden="true" />}
      {children}
    </span>
  );
}
