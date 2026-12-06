import { QueryProvider, useQueryClient } from "@hif/web/query";
import { Notice, Skeleton, ToastProvider } from "@hif/web/ui";
import { Suspense, useEffect, useMemo } from "react";

import { type Groups, useGroups } from "@/features/auth";

import { ROLE_HOME, SIGN_IN_SCREEN } from "./roles";
import { SCREENS, type Screen, visibleScreens } from "./screens";
import { Shell } from "./Shell";
import { useRole } from "./useRole";
import { useScreen } from "./useScreen";
import { useSignInRedirect } from "./useSignInRedirect";
import { useWarmScreens } from "./useWarmScreens";

interface Props {
  /** Tests pass their own screens; the app uses SCREENS. */
  screens?: Screen[];
  /** Tests pass the user's groups; the app reads them from `GET /api/me` (`MeOut.groups`). */
  me?: Groups;
}

// The app's frame: providers (data, toasts), the shell and the screen on show. It composes features; it never
// fetches (ADR-0021).
export function App({ screens = SCREENS, me }: Props) {
  return (
    <QueryProvider>
      <ToastProvider>
        <Frame screens={screens} me={me} />
      </ToastProvider>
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
  // A bare address opens the role's home; without a role, the first screen (inicio).
  const { current, go, requested } = useScreen(visible, role ? ROLE_HOME[role] : undefined);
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
  // The screen's data starts with its chunk, not after it (HIF-247); the feature makes the request.
  const client = useQueryClient();
  const prefetch = current?.prefetch;
  useEffect(() => {
    void prefetch?.(client);
  }, [prefetch, client]);
  // The other screens in reach load in the background once this one is up (HIF-247).
  useWarmScreens(visible, current);
  const View = current?.view;
  return (
    <Shell visible={visible} role={role} current={current} go={go}>
      {groups.status === "failed" && current?.id !== SIGN_IN_SCREEN && <RoleFailed />}
      <Suspense fallback={<Skeleton lines={4} />}>{View && <View />}</Suspense>
    </Shell>
  );
}

/**
 * `GET /api/me` failed, so the role is unknown. ingresar says it itself, next to the way in; a user
 * in no role group just sees the public site, and ingresar tells them why.
 */
function RoleFailed() {
  return (
    <Notice tone="danger" title="No pudimos cargar tu rol">
      Recarga la página para intentarlo de nuevo. Mientras tanto, solo ves las pantallas abiertas a
      todos.
    </Notice>
  );
}
