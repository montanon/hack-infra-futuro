import { renderWithQuery } from "@hif/web/testing";
import { screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { AuthConfig } from "@/api/client";
import type { CognitoConfig } from "@/api/cognito";

import { AuthControl } from "./AuthControl";

const config = vi.hoisted((): { current: AuthConfig } => ({ current: { mode: "disabled" } }));
const tokenSource = vi.hoisted(() => ({ set: vi.fn() }));

vi.mock("@/api/client", () => ({
  getAuthConfig: () => Promise.resolve(config.current),
  setAccessTokenSource: tokenSource.set,
}));

const COGNITO: CognitoConfig = {
  mode: "cognito",
  region: "us-east-1",
  user_pool_id: "us-east-1_TestPool1",
  client_id: "test-client-id",
  domain: "hif-test.auth.us-east-1.amazoncognito.com",
};

function idToken(email: string): string {
  return `h.${btoa(JSON.stringify({ email })).replace(/=+$/, "")}.s`;
}

function at(search: string) {
  window.history.replaceState(null, "", `/${search}`);
}

afterEach(() => {
  sessionStorage.clear();
  at("");
  vi.unstubAllGlobals();
});

describe("AuthControl", () => {
  it("says the app is read-only when authentication is off", async () => {
    config.current = { mode: "disabled" };
    renderWithQuery(<AuthControl />);
    expect(await screen.findByText("Solo lectura")).toBeInTheDocument();
  });

  it("shows the dev user, with no sign-in, in dev mode", async () => {
    config.current = { mode: "dev", email: "dev@localhost" };
    renderWithQuery(<AuthControl />);
    expect(await screen.findByText(/dev@localhost/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Iniciar sesión" })).not.toBeInTheDocument();
  });

  it("offers sign-in when nobody is signed in", async () => {
    config.current = COGNITO;
    renderWithQuery(<AuthControl />);
    expect(await screen.findByRole("button", { name: "Iniciar sesión" })).toBeInTheDocument();
    expect(tokenSource.set).toHaveBeenCalled();
  });

  it("leaves the way in to the bar when the bar has its own (Ingresar)", async () => {
    config.current = COGNITO;
    vi.stubGlobal("fetch", vi.fn());
    at("?code=abc&state=forged");
    renderWithQuery(<AuthControl offerSignIn={false} />);
    expect(await screen.findByText("No se pudo iniciar sesión")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Iniciar sesión" })).not.toBeInTheDocument();
  });

  it("completes the sign-in on Cognito's redirect and shows who is signed in", async () => {
    config.current = COGNITO;
    // As if this tab had started the sign-in (the api module's storage format).
    sessionStorage.setItem("hif.auth.pending", JSON.stringify({ state: "s-1", verifier: "v-1" }));
    vi.stubGlobal(
      "fetch",
      vi.fn(() =>
        Promise.resolve(
          Response.json({
            access_token: "a",
            id_token: idToken("operadora@example.com"),
            refresh_token: "r",
            expires_in: 3600,
          })
        )
      )
    );
    at("?screen=mapa&code=abc&state=s-1");

    renderWithQuery(<AuthControl />);

    expect(await screen.findByText("operadora@example.com")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Salir" })).toBeInTheDocument();
    expect(window.location.search).toBe("?screen=mapa");
    expect(sessionStorage.getItem("hif.auth.tokens")).toContain('"accessToken":"a"');
  });

  it("shows the sign-in again when the session ends", async () => {
    config.current = COGNITO;
    sessionStorage.setItem(
      "hif.auth.tokens",
      JSON.stringify({
        accessToken: "a",
        idToken: idToken("x@y.cl"),
        refreshToken: "r",
        expiresAt: 9e15,
      })
    );
    renderWithQuery(<AuthControl />);
    expect(await screen.findByText("x@y.cl")).toBeInTheDocument();

    sessionStorage.removeItem("hif.auth.tokens");
    window.dispatchEvent(new Event("hif:auth:session-ended"));

    expect(await screen.findByRole("button", { name: "Iniciar sesión" })).toBeInTheDocument();
  });

  it("refuses a redirect it did not start, and cleans the address", async () => {
    config.current = COGNITO;
    const fetchSpy = vi.fn();
    vi.stubGlobal("fetch", fetchSpy);
    at("?code=abc&state=forged");

    renderWithQuery(<AuthControl />);

    expect(await screen.findByText("No se pudo iniciar sesión")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Iniciar sesión" })).toBeInTheDocument();
    expect(fetchSpy).not.toHaveBeenCalled();
    expect(window.location.search).toBe("");
  });
});
