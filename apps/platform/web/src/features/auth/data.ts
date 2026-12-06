// The feature's data: the only file here that may call @/api (ADR-0021). How this deploy signs
// people in comes from the API (ADR-0029): Cognito's managed login, a dev user, or nobody.
import { queryOptions, useQuery, useQueryClient } from "@hif/web/query";
import { useEffect } from "react";

import { getAuthConfig, getMe, setAccessTokenSource } from "@/api/client";
import {
  authorizeUrl,
  type CognitoConfig,
  completeSignIn,
  emailOf,
  hasCallback,
  SESSION_ENDED_EVENT,
  SignInError,
  signOutUrl,
  storedTokens,
  validAccessToken,
  withoutCallback,
} from "@/api/cognito";

export type Session =
  | { kind: "disabled" }
  | { kind: "dev"; email: string }
  | { kind: "signedOut"; config: CognitoConfig }
  | { kind: "signInFailed"; config: CognitoConfig; message: string }
  | { kind: "signedIn"; config: CognitoConfig; email: string };

async function cognitoSession(config: CognitoConfig): Promise<Session> {
  setAccessTokenSource(() => validAccessToken(config));
  const { location, history } = window;
  if (hasCallback(location.search)) {
    try {
      await completeSignIn(config, location.search, location.origin);
    } catch (error) {
      if (!(error instanceof SignInError)) throw error;
      return { kind: "signInFailed", config, message: error.message };
    } finally {
      // The code is single-use: a reload must not try it again.
      history.replaceState(history.state, "", withoutCallback(location.pathname + location.search));
    }
  }
  const tokens = storedTokens();
  return tokens === null
    ? { kind: "signedOut", config }
    : { kind: "signedIn", config, email: emailOf(tokens.idToken) };
}

async function loadSession(): Promise<Session> {
  const config = await getAuthConfig();
  switch (config.mode) {
    case "disabled":
      return { kind: "disabled" };
    case "dev":
      return { kind: "dev", email: config.email };
    case "cognito":
      return cognitoSession(config);
  }
}

export const sessionQuery = queryOptions({
  queryKey: ["auth", "session"],
  queryFn: loadSession,
  staleTime: Infinity,
  retry: false,
});

export function useSession() {
  const client = useQueryClient();
  useEffect(() => {
    // A refused refresh ends the session (src/api/cognito.ts): read it again, so the bar shows "Iniciar sesión".
    const ended = () => void client.invalidateQueries({ queryKey: sessionQuery.queryKey });
    window.addEventListener(SESSION_ENDED_EVENT, ended);
    return () => {
      window.removeEventListener(SESSION_ENDED_EVENT, ended);
    };
  }, [client]);
  return useQuery(sessionQuery);
}

/** Sends the browser to the managed login; `email`, if given, is offered there as the login. */
export async function signIn(config: CognitoConfig, email = ""): Promise<void> {
  window.location.assign(await authorizeUrl(config, window.location.origin, email));
}

export function signOut(config: CognitoConfig): void {
  window.location.assign(signOutUrl(config, window.location.origin));
}

/** The signed-in user's groups, as far as the app knows them. */
export type Groups =
  | { status: "signedOut" } // signed out, sign-in disabled, or the session not read yet
  | { status: "loading" } // signed in, `GET /api/me` not answered yet
  | { status: "failed" } // signed in, but `GET /api/me` failed: the role is unknown
  | { status: "known"; groups: readonly string[] };

/** The signed-in user's Cognito groups (`GET /api/me`), for the app's role gating. */
export function useGroups(): Groups {
  const { data: session } = useSession();
  const signedIn = session?.kind === "signedIn" || session?.kind === "dev";
  const me = useQuery({
    queryKey: ["auth", "me", session?.kind],
    queryFn: getMe,
    enabled: signedIn,
    staleTime: Infinity,
    retry: false,
  });
  if (!signedIn) return { status: "signedOut" };
  if (me.isError) return { status: "failed" };
  if (me.data === undefined) return { status: "loading" };
  return { status: "known", groups: me.data.groups };
}
