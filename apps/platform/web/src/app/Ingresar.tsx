import { signIn, useGroups, useSession } from "@/features/auth";
import { SignInPage, type SignInStatus } from "@/features/landing";

import { signInStatus } from "./signInStatus";
import { rememberReturnUnlessSet } from "./signInReturn";
import { setDemoRole, useDemoMode, useRole } from "./useRole";

/**
 * The `ingresar` screen: the landing's sign-in page fed by the session and the role. Once signed in
 * with a role (an account's, or one picked in demo mode), App takes the user to their home or to
 * the screen they first asked for.
 */
export function Ingresar() {
  const session = useSession();
  const groups = useGroups();
  const role = useRole(groups.status === "known" ? groups.groups : undefined);
  const demo = useDemoMode();

  const status: SignInStatus = session.isPending
    ? { kind: "loading" }
    : session.isError
      ? { kind: "unavailable" }
      : signInStatus(session.data, groups, role);

  const onSignIn = (email: string) => {
    const data = session.data;
    if (data === undefined || !("config" in data)) return;
    rememberReturnUnlessSet();
    void signIn(data.config, email);
  };

  return (
    <SignInPage
      status={status}
      onSignIn={onSignIn}
      onRetry={() => void session.refetch()}
      {...(demo ? { onDemo: setDemoRole } : {})}
    />
  );
}
