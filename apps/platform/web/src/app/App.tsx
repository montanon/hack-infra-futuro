import { QueryProvider } from "@hif/web/query";
import { AppShell, Nav, Notice, Skeleton, ThemeToggle } from "@hif/web/ui";
import { Suspense, useMemo } from "react";

import { AuthControl, useGroups } from "@/features/auth";

import { SCREENS, type Screen, visibleScreens } from "./screens";
import { useRole } from "./useRole";
import { useScreen } from "./useScreen";

interface Props {
  /** Tests pass their own screens; the app uses SCREENS. */
  screens?: Screen[];
  /**
   * Tests pass the user's Cognito groups; the app reads them from `GET /api/me` (`MeOut.groups`).
   * Undefined: signed out, or not known yet.
   */
  groups?: readonly string[];
}

// The app's frame: providers, the shell and the screen on show. It composes features; it never
// fetches (ADR-0021).
export function App({ screens = SCREENS, groups }: Props) {
  return (
    <QueryProvider>
      <Frame screens={screens} groups={groups} />
    </QueryProvider>
  );
}

interface FrameProps {
  screens: Screen[];
  groups: readonly string[] | undefined;
}

function Frame({ screens, groups }: FrameProps) {
  const fetched = useGroups();
  const known = groups ?? fetched;
  const role = useRole(known);
  const visible = useMemo(() => visibleScreens(screens, role), [screens, role]);
  const { current, go } = useScreen(visible);
  const View = current?.view;
  const items = visible.map((s) => ({ id: s.id, label: s.label, href: `?screen=${s.id}` }));
  return (
    <AppShell
      brand="Hack Infra Futuro"
      nav={<Nav label="Pantallas" items={items} current={current?.id ?? ""} onNavigate={go} />}
      actions={
        <>
          <AuthControl />
          <ThemeToggle />
        </>
      }
      bleed={current?.bleed === true}
    >
      {known !== undefined && role === null && (
        <Notice tone="warning" title="Tu cuenta aún no tiene un rol">
          Para ver las pantallas de vecino, evaluador o titular, pide a quien administra la
          plataforma que te agregue a uno de esos grupos. Mientras tanto, puedes usar el mapa y los
          proyectos.
        </Notice>
      )}
      <Suspense fallback={<Skeleton lines={4} />}>{View && <View />}</Suspense>
    </AppShell>
  );
}
