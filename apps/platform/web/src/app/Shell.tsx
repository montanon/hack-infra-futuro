import { AppShell, Button, Nav, ThemeToggle } from "@hif/web/ui";
import type { MouseEvent, ReactNode } from "react";

import { AuthControl } from "@/features/auth";

import "./shell.css";
import { type Role, SIGN_IN_SCREEN } from "./roles";
import type { Screen } from "./screens";
import { type BarLink, shellBar } from "./shellNav";
import { leaveDemo, useDemoRole } from "./useRole";

interface Props {
  /** The screens this viewer sees. */
  visible: readonly Screen[];
  role: Role | null;
  current: Screen | undefined;
  go: (id: string) => void;
  children: ReactNode;
}

function plainClick(event: MouseEvent) {
  return event.button === 0 && !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey;
}

/** The frame with the public site's bar or the role's application's (shellNav.ts). */
export function Shell({ visible, role, current, go, children }: Props) {
  const bar = shellBar(visible, role, current?.id);
  const demoRole = useDemoRole();
  const items = bar.items.map((s) => ({ ...s, href: `?screen=${s.id}` }));
  // Switches screens in place when it can; otherwise (a modified click) the browser follows it.
  const open = (link: BarLink) => (event: MouseEvent) => {
    if (!plainClick(event) || !visible.some((s) => s.id === link.id)) return;
    event.preventDefault();
    // Leaving the application leaves a demo role too, so the public site is really public.
    if (link.leavesRole && demoRole !== null) leaveDemo();
    go(link.id);
  };
  // Demo mode has no account to sign out of: "Salir" drops the role, back to pick another.
  const exitDemo = () => {
    leaveDemo();
    go(SIGN_IN_SCREEN);
  };
  return (
    <AppShell
      brand={
        <a
          className="hif-app-brand"
          href={`?screen=${bar.home}`}
          onClick={open({ id: bar.home, label: "", leavesRole: false })}
        >
          <svg className="hif-app-brand__logo" viewBox="0 0 84 72" aria-hidden="true">
            <g fill="none" stroke="currentColor" strokeWidth="5">
              <circle cx="12" cy="12" r="8" />
              <circle cx="42" cy="12" r="8" />
              <circle cx="72" cy="12" r="8" />
              <path d="M20 12h14M50 12h14M42 20v28" />
            </g>
            <circle cx="42" cy="58" r="9" className="hif-app-brand__dot" />
          </svg>
          Territoria
        </a>
      }
      nav={<Nav label="Pantallas" items={items} current={current?.id ?? ""} onNavigate={go} />}
      actions={
        <>
          {bar.link !== null && (
            <a
              className="hif-button"
              data-variant="primary"
              data-size="sm"
              href={`?screen=${bar.link.id}`}
              onClick={open(bar.link)}
            >
              {bar.link.label}
            </a>
          )}
          {demoRole !== null && (
            <Button size="sm" variant="ghost" onClick={exitDemo}>
              Salir
            </Button>
          )}
          {/* The bar's own link is the way in, so the control shows only who is signed in. */}
          <AuthControl offerSignIn={false} />
          <ThemeToggle />
        </>
      }
      bleed={current?.bleed === true}
    >
      {children}
    </AppShell>
  );
}
