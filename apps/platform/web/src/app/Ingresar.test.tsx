import { renderWithQuery } from "@hif/web/testing";
import { fireEvent, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { Ingresar } from "./Ingresar";
import { rememberReturn, takeReturn } from "./signInReturn";
import { DEMO_ROLE_KEY } from "./useRole";

const config = { mode: "cognito", domain: "d", client_id: "c", region: "r", user_pool_id: "p" };

const auth = vi.hoisted(() => ({
  signIn: vi.fn(() => Promise.resolve()),
  useSession: vi.fn(),
  useGroups: vi.fn(() => ({ status: "signedOut" })),
}));
vi.mock("@/features/auth", () => auth);

function session(data: unknown) {
  auth.useSession.mockReturnValue({ isPending: false, isError: false, data, refetch: vi.fn() });
}

function at(search: string) {
  window.history.replaceState(null, "", `/${search}`);
}

beforeEach(() => {
  sessionStorage.clear();
  at("");
  auth.signIn.mockClear();
  auth.useGroups.mockReturnValue({ status: "signedOut" });
  session({ kind: "signedOut", config });
});

const continuar = () => screen.getByRole("button", { name: "Continuar" });

describe("Ingresar", () => {
  it("signs in through features/auth with the email as login_hint, returning to the role's home", () => {
    renderWithQuery(<Ingresar />);
    fireEvent.change(screen.getByLabelText("Correo"), { target: { value: "ana@correo.cl" } });
    fireEvent.click(continuar());

    expect(auth.signIn).toHaveBeenCalledWith(config, "ana@correo.cl");
    expect(takeReturn()).toBe("");
  });

  it("keeps a deep link already waiting when the visitor signs in", () => {
    rememberReturn("?screen=vista-actores");
    renderWithQuery(<Ingresar />);
    fireEvent.click(continuar());

    expect(takeReturn()).toBe("?screen=vista-actores");
  });

  it("offers no demo mode when the API signs people in with Cognito", () => {
    renderWithQuery(<Ingresar />);
    expect(screen.getByRole("region", { name: "Ingresa a tu espacio" })).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: /Modo demo/ })).not.toBeInTheDocument();
  });

  it("offers demo mode when the API's auth is in dev mode, keeping the role for the tab", () => {
    session({ kind: "dev", email: "dev@example.org" });
    auth.useGroups.mockReturnValue({ status: "known", groups: [] } as never);
    renderWithQuery(<Ingresar />);
    expect(screen.getByRole("region", { name: "Ingresa a tu espacio" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Entrar como evaluador" }));

    expect(sessionStorage.getItem(DEMO_ROLE_KEY)).toBe("evaluador");
    expect(
      screen.getByText("Hola de nuevo, dev@example.org. Abriendo tu espacio…")
    ).toBeInTheDocument();
  });

  it("shows an unreadable session as an error", () => {
    auth.useSession.mockReturnValue({ isPending: false, isError: true, refetch: vi.fn() });
    renderWithQuery(<Ingresar />);
    expect(screen.getByText("No pudimos revisar tu sesión")).toBeInTheDocument();
  });
});
