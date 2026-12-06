import { QueryProvider } from "@hif/web/query";
import { AppShell, Nav, Skeleton, ThemeToggle } from "@hif/web/ui";
import { Suspense, useMemo } from "react";

import { SCREENS, type Screen, visibleScreens } from "./screens";
import { useRole } from "./useRole";
import { useScreen } from "./useScreen";

interface Props {
  /** Tests pass their own screens; the app uses SCREENS. */
  screens?: Screen[];
  /**
   * The signed-in user's Cognito groups (`MeOut.groups` from `GET /api/me`). Left out, the user
   * counts as signed out and sees only the screens with no `roles`.
   */
  groups?: readonly string[];
}

// The app's frame: providers, the shell and the screen on show. It composes features; it never
// fetches (ADR-0021).
export function App({ screens = SCREENS, groups }: Props) {
  const role = useRole(groups);
  const visible = useMemo(() => visibleScreens(screens, role), [screens, role]);
  const { current, go } = useScreen(visible);
  const View = current?.view;
  const items = visible.map((s) => ({ id: s.id, label: s.label, href: `?screen=${s.id}` }));
  return (
    <QueryProvider>
      <AppShell
        brand="Hack Infra Futuro"
        nav={<Nav label="Pantallas" items={items} current={current?.id ?? ""} onNavigate={go} />}
        actions={<ThemeToggle />}
        bleed={current?.bleed === true}
      >
        <Suspense fallback={<Skeleton lines={4} />}>{View && <View />}</Suspense>
      </AppShell>
    </QueryProvider>
  );
}
