import { QueryProvider } from "@hif/web/query";
import { AppShell, Nav, Skeleton, ThemeToggle } from "@hif/web/ui";
import { Suspense } from "react";

import { AuthControl, SignedIn } from "@/features/auth";
import { NotificationBell } from "@/features/notifications";

import { SCREENS, type Screen } from "./screens";
import { useScreen } from "./useScreen";

interface Props {
  /** Tests pass their own screens; the app uses SCREENS. */
  screens?: Screen[];
}

// The app's frame: providers, the shell and the screen on show. It composes features; it never
// fetches (ADR-0021).
export function App({ screens = SCREENS }: Props) {
  const { current, go } = useScreen(screens);
  const View = current?.view;
  const items = screens.map((s) => ({ id: s.id, label: s.label, href: `?screen=${s.id}` }));
  return (
    <QueryProvider>
      <AppShell
        brand="Hack Infra Futuro"
        nav={<Nav label="Pantallas" items={items} current={current?.id ?? ""} onNavigate={go} />}
        actions={
          <>
            <SignedIn>
              <NotificationBell />
            </SignedIn>
            <AuthControl />
            <ThemeToggle />
          </>
        }
        bleed={current?.bleed === true}
      >
        <Suspense fallback={<Skeleton lines={4} />}>{View && <View />}</Suspense>
      </AppShell>
    </QueryProvider>
  );
}
