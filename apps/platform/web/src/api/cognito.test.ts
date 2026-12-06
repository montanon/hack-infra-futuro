import { afterEach, describe, expect, it, vi } from "vitest";

import {
  authorizeUrl,
  completeSignIn,
  type CognitoConfig,
  emailOf,
  hasCallback,
  pkceChallenge,
  SESSION_ENDED_EVENT,
  SignInError,
  signOutUrl,
  storedTokens,
  validAccessToken,
  withoutCallback,
} from "./cognito";

const CONFIG: CognitoConfig = {
  mode: "cognito",
  region: "us-east-1",
  user_pool_id: "us-east-1_TestPool1",
  client_id: "test-client-id",
  domain: "hif-test.auth.us-east-1.amazoncognito.com",
};
const ORIGIN = "https://territoria.example";

function jwt(claims: Record<string, unknown>): string {
  const part = (o: unknown) => btoa(JSON.stringify(o)).replace(/=+$/, "");
  return `${part({ alg: "RS256" })}.${part(claims)}.sig`;
}

function tokenResponse(extra: Record<string, unknown> = {}) {
  return new Response(
    JSON.stringify({
      access_token: "access-1",
      id_token: jwt({ email: "operadora@example.com" }),
      refresh_token: "refresh-1",
      expires_in: 3600,
      token_type: "Bearer",
      ...extra,
    }),
    { status: 200, headers: { "Content-Type": "application/json" } }
  );
}

function formOf(call: Parameters<typeof fetch> | undefined): URLSearchParams {
  const body = call?.[1]?.body;
  if (typeof body !== "string") throw new Error("the request has no form body");
  return new URLSearchParams(body);
}

afterEach(() => {
  sessionStorage.clear();
});

describe("PKCE", () => {
  it("derives the S256 challenge of RFC 7636's example", async () => {
    // RFC 7636, appendix B.
    expect(await pkceChallenge("dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk")).toBe(
      "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM"
    );
  });
});

describe("sign-in", () => {
  it("sends people to the managed login with a code challenge and a state", async () => {
    const url = new URL(await authorizeUrl(CONFIG, ORIGIN));
    expect(url.origin).toBe(`https://${CONFIG.domain}`);
    expect(url.pathname).toBe("/oauth2/authorize");
    expect(url.searchParams.get("response_type")).toBe("code");
    expect(url.searchParams.get("client_id")).toBe(CONFIG.client_id);
    expect(url.searchParams.get("redirect_uri")).toBe(`${ORIGIN}/`);
    expect(url.searchParams.get("scope")).toBe("openid email profile");
    expect(url.searchParams.get("code_challenge_method")).toBe("S256");
    expect(url.searchParams.get("code_challenge")).toMatch(/^[\w-]{43}$/);
    expect(url.searchParams.get("state")).toMatch(/^[\w-]{20,}$/);
    expect(url.searchParams.has("login_hint")).toBe(false);
  });

  it("passes the email the person typed as login_hint, so the managed login starts with it", async () => {
    const url = new URL(await authorizeUrl(CONFIG, ORIGIN, "ana@correo.cl"));
    expect(url.searchParams.get("login_hint")).toBe("ana@correo.cl");
  });

  it("sends no login_hint for a blank email", async () => {
    const url = new URL(await authorizeUrl(CONFIG, ORIGIN, "   "));
    expect(url.searchParams.has("login_hint")).toBe(false);
  });

  it("exchanges the code with its verifier and keeps the tokens", async () => {
    const url = new URL(await authorizeUrl(CONFIG, ORIGIN));
    const state = url.searchParams.get("state") ?? "";
    const fetchFn = vi.fn<typeof fetch>(() => Promise.resolve(tokenResponse()));

    const tokens = await completeSignIn(CONFIG, `?code=abc&state=${state}`, ORIGIN, fetchFn, 1_000);

    expect(tokens.accessToken).toBe("access-1");
    expect(tokens.expiresAt).toBe(1_000 + 3_600_000);
    expect(storedTokens()).toEqual(tokens);
    expect(fetchFn.mock.calls[0]?.[0]).toBe(`https://${CONFIG.domain}/oauth2/token`);
    const body = formOf(fetchFn.mock.calls[0]);
    expect(body.get("grant_type")).toBe("authorization_code");
    expect(body.get("code")).toBe("abc");
    expect(body.get("client_id")).toBe(CONFIG.client_id);
    expect(body.get("redirect_uri")).toBe(`${ORIGIN}/`);
    const challenge = url.searchParams.get("code_challenge");
    expect(await pkceChallenge(body.get("code_verifier") ?? "")).toBe(challenge);
  });

  it("refuses a callback whose state does not match", async () => {
    await authorizeUrl(CONFIG, ORIGIN);
    const fetchFn = vi.fn(() => Promise.resolve(tokenResponse()));
    await expect(completeSignIn(CONFIG, "?code=abc&state=forged", ORIGIN, fetchFn)).rejects.toThrow(
      SignInError
    );
    expect(fetchFn).not.toHaveBeenCalled();
    expect(storedTokens()).toBeNull();
  });

  it("refuses a callback nobody started", async () => {
    const fetchFn = vi.fn(() => Promise.resolve(tokenResponse()));
    await expect(completeSignIn(CONFIG, "?code=abc&state=s", ORIGIN, fetchFn)).rejects.toThrow(
      SignInError
    );
    expect(fetchFn).not.toHaveBeenCalled();
  });

  it("reports Cognito's own error", async () => {
    await expect(
      completeSignIn(CONFIG, "?error=access_denied&state=s", ORIGIN, vi.fn())
    ).rejects.toThrow(/access_denied/);
  });

  it("reports a refused exchange", async () => {
    const url = new URL(await authorizeUrl(CONFIG, ORIGIN));
    const state = url.searchParams.get("state") ?? "";
    const fetchFn = vi.fn(() => Promise.resolve(new Response("{}", { status: 400 })));
    await expect(
      completeSignIn(CONFIG, `?code=abc&state=${state}`, ORIGIN, fetchFn)
    ).rejects.toThrow(SignInError);
  });
});

describe("the callback in the address", () => {
  it("is recognised and removed, keeping the rest", () => {
    expect(hasCallback("?code=abc&state=s")).toBe(true);
    expect(hasCallback("?error=access_denied&state=s")).toBe(true);
    expect(hasCallback("?screen=mapa")).toBe(false);
    expect(withoutCallback("/?screen=mapa&code=abc&state=s")).toBe("/?screen=mapa");
    expect(withoutCallback("/?code=abc&state=s")).toBe("/");
  });
});

describe("access tokens", () => {
  it("are none before sign-in", async () => {
    expect(await validAccessToken(CONFIG, vi.fn(), 0)).toBeNull();
  });

  it("are refreshed shortly before they expire, keeping the refresh token", async () => {
    sessionStorage.setItem(
      "hif.auth.tokens",
      JSON.stringify({
        accessToken: "old",
        idToken: jwt({ email: "a@b.c" }),
        refreshToken: "r-1",
        expiresAt: 100_000,
      })
    );
    const fetchFn = vi.fn<typeof fetch>(() =>
      Promise.resolve(tokenResponse({ access_token: "new", refresh_token: undefined }))
    );

    expect(await validAccessToken(CONFIG, fetchFn, 10_000)).toBe("old");
    expect(fetchFn).not.toHaveBeenCalled();

    expect(await validAccessToken(CONFIG, fetchFn, 50_000)).toBe("new");
    const body = formOf(fetchFn.mock.calls[0]);
    expect(body.get("grant_type")).toBe("refresh_token");
    expect(body.get("refresh_token")).toBe("r-1");
    expect(storedTokens()?.refreshToken).toBe("r-1");
  });

  it("forget the session when the refresh is refused", async () => {
    sessionStorage.setItem(
      "hif.auth.tokens",
      JSON.stringify({ accessToken: "old", idToken: "x", refreshToken: "r", expiresAt: 0 })
    );
    const fetchFn = vi.fn(() => Promise.resolve(new Response("{}", { status: 400 })));
    const ended = vi.fn();
    window.addEventListener(SESSION_ENDED_EVENT, ended);
    expect(await validAccessToken(CONFIG, fetchFn, 10_000)).toBeNull();
    window.removeEventListener(SESSION_ENDED_EVENT, ended);
    expect(storedTokens()).toBeNull();
    expect(ended).toHaveBeenCalledOnce();
  });
});

describe("the session", () => {
  it("shows the e-mail of the ID token", () => {
    expect(emailOf(jwt({ email: "operadora@example.com" }))).toBe("operadora@example.com");
    expect(emailOf("garbage")).toBe("");
  });

  it("signs out at Cognito and forgets the tokens", () => {
    sessionStorage.setItem("hif.auth.tokens", "{}");
    const url = new URL(signOutUrl(CONFIG, ORIGIN));
    expect(url.href).toBe(
      `https://${CONFIG.domain}/logout?client_id=${CONFIG.client_id}&logout_uri=${encodeURIComponent(`${ORIGIN}/`)}`
    );
    expect(sessionStorage.getItem("hif.auth.tokens")).toBeNull();
  });
});
