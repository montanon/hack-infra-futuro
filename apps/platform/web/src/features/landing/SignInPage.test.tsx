import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { SignInPage, type SignInStatus } from "./SignInPage";

function page(status: SignInStatus, devHref?: (role: string) => string) {
  const onSignIn = vi.fn();
  const onRetry = vi.fn();
  render(
    <SignInPage
      status={status}
      onSignIn={onSignIn}
      onRetry={onRetry}
      {...(devHref ? { devHref } : {})}
    />
  );
  return { onSignIn, onRetry };
}

describe("SignInPage", () => {
  it("shows the three roles, each saying what that person does here, and one sign-in button", () => {
    const { onSignIn } = page({ kind: "signedOut" });

    for (const title of ["Vecino", "Evaluador (SEA y servicios)", "Titular"]) {
      expect(screen.getByRole("heading", { name: title })).toBeInTheDocument();
    }
    expect(screen.getByText(/participa con observaciones fundadas/)).toBeInTheDocument();
    const buttons = screen.getAllByRole("button", { name: "Iniciar sesión" });
    expect(buttons).toHaveLength(1);
    fireEvent.click(screen.getByRole("button", { name: "Iniciar sesión" }));
    expect(onSignIn).toHaveBeenCalledOnce();
  });

  it("offers entering as each role only when given the development links", () => {
    page({ kind: "signedOut" }, (role) => `?rol=${role}`);
    const vecino = screen.getByRole("link", { name: "Entrar como vecino (dev)" });
    expect(vecino).toHaveAttribute("href", "?rol=vecino");
    expect(screen.getAllByRole("link", { name: /\(dev\)/ })).toHaveLength(3);
  });

  it("has no development links without them (production builds)", () => {
    page({ kind: "signedOut" });
    expect(screen.queryByRole("link", { name: /\(dev\)/ })).not.toBeInTheDocument();
  });

  it("shows loading while the session is read, with no sign-in button yet", () => {
    page({ kind: "loading" });
    expect(screen.getByRole("status", { name: "Revisando tu sesión" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Iniciar sesión" })).not.toBeInTheDocument();
  });

  it("shows an unavailable session as an error with a retry", () => {
    const { onRetry } = page({ kind: "unavailable" });
    const alert = screen.getByRole("alert");
    expect(within(alert).getByText("No pudimos revisar tu sesión")).toBeInTheDocument();
    fireEvent.click(within(alert).getByRole("button", { name: "Reintentar" }));
    expect(onRetry).toHaveBeenCalledOnce();
  });

  it("shows why sign-in failed, and lets the person try again", () => {
    page({ kind: "failed", message: "El código expiró." });
    expect(screen.getByText("No se pudo iniciar sesión")).toBeInTheDocument();
    expect(screen.getByText("El código expiró.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Iniciar sesión" })).toBeInTheDocument();
  });

  it("tells a signed-in user with no role what to do next", () => {
    page({ kind: "noRole" });
    expect(screen.getByText("Tu cuenta aún no tiene un rol")).toBeInTheDocument();
    expect(screen.getByText(/Pide a quien administra la plataforma/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Iniciar sesión" })).not.toBeInTheDocument();
  });

  it("says when this deploy has no sign-in", () => {
    page({ kind: "disabled" });
    expect(screen.getByText("El ingreso está desactivado en este despliegue")).toBeInTheDocument();
  });

  it("invites the dev user to pick a role, without the no-role warning", () => {
    page({ kind: "pickRole" }, (role) => `?rol=${role}`);
    expect(screen.getByText("Elige un rol abajo para entrar.")).toBeInTheDocument();
    expect(screen.queryByText("Tu cuenta aún no tiene un rol")).not.toBeInTheDocument();
  });

  it("does not invite picking a role when the cards have nothing to pick (production build)", () => {
    page({ kind: "pickRole" });
    expect(screen.queryByText("Elige un rol abajo para entrar.")).not.toBeInTheDocument();
  });
});
