import { signIn, useGroups, useSession } from "@/features/auth";
import { SignInPage, type SignInRole, type SignInStatus } from "@/features/landing";

import { ROLE_HOME } from "./roles";
import { signInStatus } from "./signInStatus";
import { rememberReturnUnlessSet } from "./signInReturn";
import { useRole } from "./useRole";

/** Development builds: enter as a role without Cognito, straight to its home. */
const devHref = (role: SignInRole) => `?screen=${ROLE_HOME[role]}&rol=${role}`;

/**
 * The `ingresar` screen: the landing's sign-in page fed by the session and the role. Once signed in
 * with a role, App takes the user to their home or to the screen they first asked for.
 */
export function Ingresar() {
  const session = useSession();
  const groups = useGroups();
  const role = useRole(groups.status === "known" ? groups.groups : undefined);

  const status: SignInStatus = session.isPending
    ? { kind: "loading" }
    : session.isError
      ? { kind: "unavailable" }
      : signInStatus(session.data, groups, role);

  const onSignIn = () => {
    const data = session.data;
    if (data === undefined || !("config" in data)) return;
    rememberReturnUnlessSet();
    void signIn(data.config);
  };

  return (
    <SignInPage
      status={status}
      onSignIn={onSignIn}
      onRetry={() => void session.refetch()}
      {...(import.meta.env.DEV ? { devHref } : {})}
    />
  );
}
