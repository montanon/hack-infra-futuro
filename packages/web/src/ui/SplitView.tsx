import type { ReactNode } from "react";

interface SplitViewProps {
  /** A Panel beside the content, or nothing. A list screen passes the selected record's Panel. */
  panel: ReactNode;
  children: ReactNode;
}

/** Content with an optional side panel, inside one screen: list and detail side by side. */
export function SplitView({ panel, children }: SplitViewProps) {
  const open = panel !== undefined && panel !== null && panel !== false;
  return (
    <div className="hif-split" data-panel={open}>
      <div className="hif-split__content">{children}</div>
      {open && panel}
    </div>
  );
}
