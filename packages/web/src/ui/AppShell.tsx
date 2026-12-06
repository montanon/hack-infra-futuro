import type { ReactNode } from "react";

import { isShown } from "./cx";

interface AppShellProps {
  /** The product's name or mark, at the start of the top bar. */
  brand: ReactNode;
  /** The screen list: usually a Nav. */
  nav?: ReactNode;
  /** At the end of the top bar: a status badge, a button. */
  actions?: ReactNode;
  /** A side panel beside the screen, such as a Panel with the selected record. */
  panel?: ReactNode;
  /** The screen fills the area edge to edge (a map); otherwise it sits in the page column. */
  bleed?: boolean;
  children: ReactNode;
}

/** The frame every screen sits in: top bar, main area, optional side panel. */
export function AppShell({ brand, nav, actions, panel, bleed = false, children }: AppShellProps) {
  return (
    <div className="hif-shell" data-panel={isShown(panel)}>
      <header className="hif-shell__bar">
        <div className="hif-shell__brand">{brand}</div>
        {nav}
        {actions !== undefined && <div className="hif-shell__actions">{actions}</div>}
      </header>
      <main className="hif-shell__main" data-bleed={bleed}>
        {children}
      </main>
      {panel}
    </div>
  );
}
