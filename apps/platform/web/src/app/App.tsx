import { QueryProvider } from "@hif/web/query";
import { AppShell, Nav, Notice, Skeleton, ThemeToggle } from "@hif/web/ui";
import { Suspense, useMemo } from "react";

import { AuthControl, type Groups, SignedIn, useGroups } from "@/features/auth";
import { NotificationBell } from "@/features/notifications";

import { noticeHome, SIGN_IN_SCREEN } from "./roles";
import { SCREENS, type Screen, visibleScreens } from "./screens";
import { useRole } from "./useRole";
import { useScreen } from "./useScreen";
import { useSignInRedirect } from "./useSignInRedirect";

interface Props {
  /** Tests pass their own screens; the app uses SCREENS. */
  screens?: Screen[];
  /** Tests pass the user's groups; the app reads them from `GET /api/me` (`MeOut.groups`). */
  me?: Groups;
}

// The app's frame: providers, the shell and the screen on show. It composes features; it never
// fetches (ADR-0021).
export function App({ screens = SCREENS, me }: Props) {
  return (
    <QueryProvider>
      <Frame screens={screens} me={me} />
    </QueryProvider>
  );
}

interface FrameProps {
  screens: Screen[];
  me: Groups | undefined;
}

function Frame({ screens, me }: FrameProps) {
  const fetched = useGroups();
  const groups = me ?? fetched;
  const role = useRole(groups.status === "known" ? groups.groups : undefined);
  const visible = useMemo(() => visibleScreens(screens, role), [screens, role]);
  const { current, go, requested } = useScreen(visible);
  useSignInRedirect({
    screens,
    visible,
    role,
    groups,
    given: me !== undefined,
    requested,
    current,
    go,
  });
  const View = current?.view;
  const items = visible.map((s) => ({ id: s.id, label: s.label, href: `?screen=${s.id}` }));
  return (
    <AppShell
      brand="Hack Infra Futuro"
      nav={<Nav label="Pantallas" items={items} current={current?.id ?? ""} onNavigate={go} />}
      actions={
        <>
          <SignedIn>
            <NotificationBell home={noticeHome(role)} />
          </SignedIn>
          <AuthControl />
          <ThemeToggle />
        </>
      }
      bleed={current?.bleed === true}
    >
      {role === null && <RoleNotice groups={groups} screenId={current?.id} />}
      <Suspense fallback={<Skeleton lines={4} />}>{View && <View />}</Suspense>
    </AppShell>
  );
}

/** Why a signed-in user sees no role screens: no role group yet, or `GET /api/me` failed. */
function RoleNotice({ groups, screenId }: { groups: Groups; screenId: string | undefined }) {
  // ingresar says it itself, next to the way in.
  if (screenId === SIGN_IN_SCREEN) return null;
  if (groups.status === "failed") {
    return (
      <Notice tone="danger" title="No pudimos cargar tu rol">
        Recarga la página para intentarlo de nuevo. Mientras tanto, solo ves las pantallas abiertas
        a todos.
      </Notice>
    );
  }
  if (groups.status !== "known") return null;
  return (
    <Notice tone="warning" title="Tu cuenta aún no tiene un rol">
      Para ver las pantallas de vecino, evaluador o titular, pide a quien administra la plataforma
      que te agregue a uno de esos grupos. Mientras tanto, puedes usar las pantallas abiertas a
      todos.
    </Notice>
  );
}
