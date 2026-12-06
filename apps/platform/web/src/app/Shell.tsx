import { AppShell, Nav, ThemeToggle } from "@hif/web/ui";
import type { MouseEvent, ReactNode } from "react";

import { AuthControl, SignedIn } from "@/features/auth";
import { NotificationBell } from "@/features/notifications";

import "./shell.css";
import { noticeHome, type Role } from "./roles";
import type { Screen } from "./screens";
import { type BarLink, followsLink, shellBar } from "./shellNav";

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
  const items = bar.items.map((s) => ({ ...s, href: `?screen=${s.id}` }));
  // Switches screens in place when it can; otherwise the browser follows the link.
  const open = (link: BarLink) => (event: MouseEvent) => {
    if (!plainClick(event) || !visible.some((s) => s.id === link.id)) return;
    if (followsLink(link, import.meta.env.DEV, window.location.search)) return;
    event.preventDefault();
    go(link.id);
  };
  return (
    <AppShell
      brand={
        <a
          className="hif-app-brand"
          href={`?screen=${bar.home}`}
          onClick={open({ id: bar.home, label: "", leavesRole: false })}
        >
          Hack Infra Futuro
        </a>
      }
      nav={<Nav label="Pantallas" items={items} current={current?.id ?? ""} onNavigate={go} />}
      actions={
        <>
          {bar.kind === "app" && (
            <SignedIn>
              <NotificationBell home={noticeHome(role)} />
            </SignedIn>
          )}
          <a
            className="hif-button"
            data-variant={bar.kind === "app" ? "ghost" : "primary"}
            data-size="sm"
            href={`?screen=${bar.link.id}`}
            onClick={open(bar.link)}
          >
            {bar.link.label}
          </a>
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
