// Sign-in with a Cognito user pool's managed login: OAuth 2.0 authorization code + PKCE, for a
// public client with no secret (ADR-0029). The tokens live in sessionStorage: one tab, gone when it
// closes. Only the access token is sent to the API; the ID token is read for display only.
import type { components } from "./schema.gen";

export type CognitoConfig = components["schemas"]["CognitoAuthConfig"];

export interface Tokens {
  accessToken: string;
  idToken: string;
  refreshToken: string;
  /** Epoch milliseconds. */
  expiresAt: number;
}

/** The sign-in round trip failed: Cognito said no, the state did not match, or the exchange failed. */
export class SignInError extends Error {
  override name = "SignInError";
}

/** Fired on window when a refresh is refused and the session is over, so the UI can show it. */
export const SESSION_ENDED_EVENT = "hif:auth:session-ended";

const PENDING_KEY = "hif.auth.pending";
const TOKENS_KEY = "hif.auth.tokens";
const SCOPES = "openid email profile";
/** Refresh when the access token has less than this left, so a request never races its expiry. */
const REFRESH_MARGIN_MS = 60_000;
const CALLBACK_PARAMS = ["code", "state", "error", "error_description"];

type Fetch = typeof fetch;

function base64Url(bytes: Uint8Array): string {
  let binary = "";
  for (const b of bytes) binary += String.fromCharCode(b);
  return btoa(binary).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

function randomToken(bytes = 32): string {
  return base64Url(crypto.getRandomValues(new Uint8Array(bytes)));
}

/** The S256 code challenge of a PKCE verifier (RFC 7636 §4.2). */
export async function pkceChallenge(verifier: string): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(verifier));
  return base64Url(new Uint8Array(digest));
}

function redirectUri(origin: string): string {
  return `${origin}/`;
}

/**
 * Where to send the browser to sign in. Remembers the state and verifier for the callback. The
 * email the person typed, if any, goes as `login_hint` so the managed login starts with it.
 */
export async function authorizeUrl(
  config: CognitoConfig,
  origin: string,
  loginHint = ""
): Promise<string> {
  const state = randomToken();
  const verifier = randomToken(48);
  sessionStorage.setItem(PENDING_KEY, JSON.stringify({ state, verifier }));
  const url = new URL(`https://${config.domain}/oauth2/authorize`);
  const params = new URLSearchParams({
    response_type: "code",
    client_id: config.client_id,
    redirect_uri: redirectUri(origin),
    scope: SCOPES,
    state,
    code_challenge_method: "S256",
    code_challenge: await pkceChallenge(verifier),
  });
  const hint = loginHint.trim();
  if (hint !== "") params.set("login_hint", hint);
  url.search = params.toString();
  return url.toString();
}

/** Whether the address is Cognito's redirect back (a code or an error). */
export function hasCallback(search: string): boolean {
  const params = new URLSearchParams(search);
  return params.has("code") || params.has("error");
}

/** The path and query without the callback's parameters, for `history.replaceState`. */
export function withoutCallback(pathAndQuery: string): string {
  const url = new URL(pathAndQuery, "http://x");
  for (const name of CALLBACK_PARAMS) url.searchParams.delete(name);
  return `${url.pathname}${url.search}`;
}

type Json = Record<string, unknown>;

function parseObject(raw: string): Json {
  try {
    const parsed: unknown = JSON.parse(raw);
    return typeof parsed === "object" && parsed !== null ? (parsed as Json) : {};
  } catch {
    return {};
  }
}

function stringField(o: Json, key: string): string | null {
  const v = o[key];
  return typeof v === "string" ? v : null;
}

function numberField(o: Json, key: string): number | null {
  const v = o[key];
  return typeof v === "number" ? v : null;
}

/** The PKCE verifier of the sign-in this tab started with ``state``; throws if there is none. */
function takeVerifier(state: string | null): string {
  const raw = sessionStorage.getItem(PENDING_KEY);
  sessionStorage.removeItem(PENDING_KEY);
  const pending = raw === null ? {} : parseObject(raw);
  const verifier = stringField(pending, "verifier");
  if (state === null || verifier === null || stringField(pending, "state") !== state) {
    throw new SignInError("The sign-in response does not match a sign-in started here");
  }
  return verifier;
}

/** Finishes sign-in from the callback's query string: checks the state, exchanges the code. */
export async function completeSignIn(
  config: CognitoConfig,
  search: string,
  origin: string,
  fetchFn: Fetch = fetch,
  now: number = Date.now()
): Promise<Tokens> {
  const params = new URLSearchParams(search);
  const error = params.get("error");
  if (error !== null) {
    sessionStorage.removeItem(PENDING_KEY);
    throw new SignInError(`Cognito refused the sign-in: ${error}`);
  }
  const verifier = takeVerifier(params.get("state"));
  const code = params.get("code");
  if (code === null) throw new SignInError("The sign-in response has no code");
  const tokens = await requestTokens(
    config,
    {
      grant_type: "authorization_code",
      code,
      redirect_uri: redirectUri(origin),
      code_verifier: verifier,
    },
    fetchFn,
    now,
    null
  );
  saveTokens(tokens);
  return tokens;
}

async function requestTokens(
  config: CognitoConfig,
  grant: Record<string, string>,
  fetchFn: Fetch,
  now: number,
  previousRefresh: string | null
): Promise<Tokens> {
  const response = await fetchFn(`https://${config.domain}/oauth2/token`, {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({ ...grant, client_id: config.client_id }).toString(),
  });
  if (!response.ok) {
    throw new SignInError(`Cognito refused the token request (${String(response.status)})`);
  }
  const body = parseObject(await response.text());
  const accessToken = stringField(body, "access_token");
  const idToken = stringField(body, "id_token");
  const expiresIn = numberField(body, "expires_in");
  // A refresh grant answers no new refresh token: keep the one we have.
  const refreshToken = stringField(body, "refresh_token") ?? previousRefresh;
  if (accessToken === null || idToken === null || expiresIn === null || refreshToken === null) {
    throw new SignInError("Cognito answered the token request without tokens");
  }
  return { accessToken, idToken, refreshToken, expiresAt: now + expiresIn * 1000 };
}

function saveTokens(tokens: Tokens): void {
  sessionStorage.setItem(TOKENS_KEY, JSON.stringify(tokens));
}

/** The signed-in session's tokens, or null when nobody is signed in in this tab. */
export function storedTokens(): Tokens | null {
  const raw = sessionStorage.getItem(TOKENS_KEY);
  if (raw === null) return null;
  const t = parseObject(raw);
  const accessToken = stringField(t, "accessToken");
  const idToken = stringField(t, "idToken");
  const refreshToken = stringField(t, "refreshToken");
  const expiresAt = numberField(t, "expiresAt");
  if (accessToken === null || idToken === null || refreshToken === null || expiresAt === null) {
    sessionStorage.removeItem(TOKENS_KEY); // a corrupt entry is the same as no session
    return null;
  }
  return { accessToken, idToken, refreshToken, expiresAt };
}

/** An access token good for at least a minute, refreshing it if needed; null when signed out. */
export async function validAccessToken(
  config: CognitoConfig,
  fetchFn: Fetch = fetch,
  now: number = Date.now()
): Promise<string | null> {
  const tokens = storedTokens();
  if (tokens === null) return null;
  if (tokens.expiresAt - now > REFRESH_MARGIN_MS) return tokens.accessToken;
  try {
    const fresh = await requestTokens(
      config,
      { grant_type: "refresh_token", refresh_token: tokens.refreshToken },
      fetchFn,
      now,
      tokens.refreshToken
    );
    saveTokens(fresh);
    return fresh.accessToken;
  } catch (error) {
    if (!(error instanceof SignInError)) throw error;
    // The refresh token expired or was revoked: the session is over.
    sessionStorage.removeItem(TOKENS_KEY);
    window.dispatchEvent(new Event(SESSION_ENDED_EVENT));
    return null;
  }
}

/** The e-mail claim of an ID token, for display only (never for authorization). */
export function emailOf(idToken: string): string {
  const payload = idToken.split(".")[1];
  if (payload === undefined) return "";
  try {
    const json: unknown = JSON.parse(atob(payload.replace(/-/g, "+").replace(/_/g, "/")));
    return typeof json === "object" &&
      json !== null &&
      "email" in json &&
      typeof json.email === "string"
      ? json.email
      : "";
  } catch {
    return "";
  }
}

/** Forgets the tokens and returns Cognito's sign-out address, which comes back to the app. */
export function signOutUrl(config: CognitoConfig, origin: string): string {
  sessionStorage.removeItem(TOKENS_KEY);
  sessionStorage.removeItem(PENDING_KEY);
  const url = new URL(`https://${config.domain}/logout`);
  url.search = new URLSearchParams({
    client_id: config.client_id,
    logout_uri: redirectUri(origin),
  }).toString();
  return url.toString();
}
