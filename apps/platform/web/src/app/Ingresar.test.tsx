import { renderWithQuery } from "@hif/web/testing";
import { fireEvent, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { Ingresar } from "./Ingresar";

const config = { mode: "cognito", domain: "d", client_id: "c", region: "r", user_pool_id: "p" };

const auth = vi.hoisted(() => ({
  signIn: vi.fn(() => Promise.resolve()),
  useSession: vi.fn(),
  useGroups: vi.fn(() => ({ status: "signedOut" })),
}));
vi.mock("@/features/auth", () => auth);

beforeEach(() => {
  sessionStorage.clear();
  auth.signIn.mockClear();
  auth.useSession.mockReturnValue({
    isPending: false,
    isError: false,
    data: { kind: "signedOut", config },
    refetch: vi.fn(),
  });
});
afterEach(() => {
  vi.unstubAllEnvs();
});

describe("Ingresar", () => {
  it("signs in through features/auth, keeping the role's home as the place to return", () => {
    renderWithQuery(<Ingresar />);
    fireEvent.click(screen.getByRole("button", { name: "Iniciar sesión" }));

    expect(auth.signIn).toHaveBeenCalledWith(config);
    expect(sessionStorage.getItem("hif.ingresar.return")).toBe("");
  });

  it("keeps a deep link already waiting when the visitor signs in", () => {
    sessionStorage.setItem("hif.ingresar.return", "vista-actores");
    renderWithQuery(<Ingresar />);
    fireEvent.click(screen.getByRole("button", { name: "Iniciar sesión" }));

    expect(sessionStorage.getItem("hif.ingresar.return")).toBe("vista-actores");
  });

  it("offers entering as a role through ?rol= in development builds, to its home", () => {
    renderWithQuery(<Ingresar />);
    expect(screen.getByRole("link", { name: "Entrar como titular (dev)" })).toHaveAttribute(
      "href",
      "?screen=titular&rol=titular"
    );
  });

  it("never offers it in production builds", () => {
    vi.stubEnv("DEV", false);
    renderWithQuery(<Ingresar />);
    expect(screen.queryByRole("link", { name: /\(dev\)/ })).not.toBeInTheDocument();
  });

  it("shows an unreadable session as an error", () => {
    auth.useSession.mockReturnValue({ isPending: false, isError: true, refetch: vi.fn() });
    renderWithQuery(<Ingresar />);
    expect(screen.getByText("No pudimos revisar tu sesión")).toBeInTheDocument();
  });
});
