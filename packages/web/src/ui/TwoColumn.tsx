import type { ReactNode } from "react";

import { isShown } from "./cx";

interface TwoColumnProps {
  main: ReactNode;
  /** The right rail: deadlines, the project's card, documents. Nothing gives main the width. */
  rail?: ReactNode;
  /** Names the rail for screen readers. */
  railLabel?: string;
}

/** Main column (2/3) and a right rail (1/3); below 900 px the rail stacks under main. */
export function TwoColumn({ main, rail, railLabel = "Información del caso" }: TwoColumnProps) {
  const hasRail = isShown(rail);
  return (
    <div className="hif-two-column" data-rail={hasRail}>
      <div className="hif-two-column__main">{main}</div>
      {hasRail && (
        <aside className="hif-two-column__rail" aria-label={railLabel}>
          {rail}
        </aside>
      )}
    </div>
  );
}
