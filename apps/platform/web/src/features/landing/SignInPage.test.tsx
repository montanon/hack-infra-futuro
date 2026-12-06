import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { SignInPage, type SignInRole, type SignInStatus } from "./SignInPage";

function page(status: SignInStatus, demo = false) {
  const onSignIn = vi.fn<(email: string) => void>();
  const onRetry = vi.fn();
  const onDemo = vi.fn<(role: SignInRole) => void>();
  render(
    <SignInPage
      status={status}
      onSignIn={onSignIn}
      onRetry={onRetry}
      {...(demo ? { onDemo } : {})}
    />
  );
  return { onSignIn, onRetry, onDemo };
}

const signInCard = () => screen.getByRole("region", { name: "Ingresa a tu espacio" });
const demoCard = () => screen.queryByRole("region", { name: /Modo demo/ });

describe("SignInPage", () => {
  it("asks for the email and continues to the secure sign-in page with it", () => {
    const { onSignIn } = page({ kind: "signedOut" });
    const card = signInCard();
    fireEvent.change(within(card).getByLabelText("Correo"), {
      target: { value: "ana@correo.cl" },
    });
    fireEvent.click(within(card).getByRole("button", { name: "Continuar" }));
    expect(onSignIn).toHaveBeenCalledWith("ana@correo.cl");
    expect(
      within(card).getByText("Te pediremos tu contraseña en la página segura de ingreso.")
    ).toBeInTheDocument();
    expect(within(card).getByText(/Pídela a quien administra la plataforma/)).toBeInTheDocument();
  });

  it("has no demo card and no role description cards without demo mode", () => {
    page({ kind: "signedOut" });
    expect(demoCard()).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Entrar como/ })).not.toBeInTheDocument();
    expect(screen.queryByText(/participa con observaciones fundadas/)).not.toBeInTheDocument();
  });

  it("shows both cards in demo mode, the demo one entering as each role", () => {
    const { onDemo } = page({ kind: "pickRole" }, true);
    expect(signInCard()).toBeInTheDocument();
    const card = screen.getByRole("region", { name: /Modo demo/ });
    expect(within(card).getByText("DEMO")).toBeInTheDocument();
    expect(
      within(card).getByText("Nada de lo que hagas aquí afecta un expediente real.")
    ).toBeInTheDocument();
    for (const role of ["vecino", "titular", "evaluador"]) {
      expect(within(card).getByRole("button", { name: `Entrar como ${role}` })).toBeInTheDocument();
    }
    fireEvent.click(within(card).getByRole("button", { name: "Entrar como titular" }));
    expect(onDemo).toHaveBeenCalledWith("titular");
  });

  it("says account sign-in is off where only the demo works (a dev session)", () => {
    page({ kind: "pickRole" }, true);
    expect(within(signInCard()).getByRole("button", { name: "Continuar" })).toBeDisabled();
    expect(within(signInCard()).getByText(/usa el modo demo/)).toBeInTheDocument();
  });

  it("greets a returning user with no form while their space opens", () => {
    page({ kind: "signedIn", email: "ana@correo.cl" }, true);
    expect(
      screen.getByText("Hola de nuevo, ana@correo.cl. Abriendo tu espacio…")
    ).toBeInTheDocument();
    expect(screen.queryByLabelText("Correo")).not.toBeInTheDocument();
    expect(demoCard()).not.toBeInTheDocument();
  });

  it("shows loading while the session is read, with no form yet", () => {
    page({ kind: "loading" });
    expect(screen.getByRole("status", { name: "Revisando tu sesión" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Continuar" })).not.toBeInTheDocument();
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
    expect(screen.getByRole("button", { name: "Continuar" })).toBeEnabled();
  });

  it("tells a signed-in user with no role what to do next", () => {
    page({ kind: "noRole" });
    expect(screen.getByText("Tu cuenta aún no tiene un rol")).toBeInTheDocument();
    expect(screen.getByText(/Pide a quien administra la plataforma/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Continuar" })).not.toBeInTheDocument();
  });

  it("says when this deploy has no sign-in", () => {
    page({ kind: "disabled" });
    expect(screen.getByText("El ingreso está desactivado en este despliegue")).toBeInTheDocument();
  });
});
