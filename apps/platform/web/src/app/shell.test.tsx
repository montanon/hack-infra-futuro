import { fireEvent, render, screen, within } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type * as Auth from "@/features/auth";
import type { Groups } from "@/features/auth";

import { App } from "./App";
import { SCREENS, type Screen } from "./screens";

// The bell needs a signed-in session and its own API; what matters here is which bar shows it.
vi.mock("@/features/notifications", () => ({
  NotificationBell: ({ home }: { home: string }) => (
    <button type="button">Notificaciones {home}</button>
  ),
}));
vi.mock("@/features/auth", async (importOriginal) => ({
  ...(await importOriginal<typeof Auth>()),
  SignedIn: ({ children }: { children: ReactNode }) => children,
}));

/** The real screen list, each screen a stub that names itself. */
const STUBBED: Screen[] = SCREENS.map((s) => ({
  ...s,
  view: () => <p>pantalla {s.id}</p>,
}));

const known = (groups: string[]): Groups => ({ status: "known", groups });

function at(search: string) {
  window.history.replaceState(null, "", `/${search}`);
}

afterEach(() => {
  at("");
});

const bar = () => screen.getByRole("banner");
const navLabels = () =>
  within(screen.getByRole("navigation", { name: "Pantallas" }))
    .getAllByRole("link")
    .map((l) => l.textContent);
const bell = () => screen.queryByRole("button", { name: /Notificaciones/ });

describe("the public site", () => {
  it("opens inicio at a bare address, with Inicio and Mapa and the way in", async () => {
    render(<App screens={STUBBED} me={{ status: "signedOut" }} />);
    expect(await screen.findByText("pantalla inicio")).toBeInTheDocument();
    expect(navLabels()).toEqual(["Inicio", "Mapa"]);
    expect(within(bar()).getByRole("link", { name: "Ingresar" })).toHaveAttribute(
      "href",
      "?screen=ingresar"
    );
    expect(bell()).not.toBeInTheDocument();
    expect(within(bar()).queryByRole("link", { name: "Sitio público" })).not.toBeInTheDocument();
  });

  it("takes the visitor to ingresar from the bar", async () => {
    render(<App screens={STUBBED} me={{ status: "signedOut" }} />);
    fireEvent.click(within(bar()).getByRole("link", { name: "Ingresar" }));
    expect(await screen.findByText("pantalla ingresar")).toBeInTheDocument();
  });

  it.each(["inicio", "mapa"])("shows no 'no role' notice on %s", async (id) => {
    at(`?screen=${id}`);
    render(<App screens={STUBBED} me={known(["dev"])} />);
    expect(await screen.findByText(`pantalla ${id}`)).toBeInTheDocument();
    expect(screen.queryByText("Tu cuenta aún no tiene un rol")).not.toBeInTheDocument();
    expect(navLabels()).toEqual(["Inicio", "Mapa"]);
  });

  it("still says the role could not be loaded when GET /api/me fails", () => {
    render(<App screens={STUBBED} me={{ status: "failed" }} />);
    expect(screen.getByRole("alert")).toHaveTextContent("No pudimos cargar tu rol");
  });

  it("offers a viewer with a role the way to their space on inicio", async () => {
    at("?screen=inicio");
    render(<App screens={STUBBED} me={known(["evaluador"])} />);
    expect(await screen.findByText("pantalla inicio")).toBeInTheDocument();
    expect(navLabels()).toEqual(["Inicio", "Mapa"]);
    expect(within(bar()).queryByRole("link", { name: "Ingresar" })).not.toBeInTheDocument();
    expect(bell()).not.toBeInTheDocument();
    fireEvent.click(within(bar()).getByRole("link", { name: "Ir a mi espacio" }));
    expect(await screen.findByText("pantalla evaluador")).toBeInTheDocument();
  });
});

describe("the application", () => {
  it("opens the role's home at a bare address, with only its screens and the map", async () => {
    render(<App screens={STUBBED} me={known(["vecino"])} />);
    expect(await screen.findByText("pantalla vecino")).toBeInTheDocument();
    expect(navLabels()).toEqual(["Mis proyectos", "Mapa"]);
    expect(bell()).toBeInTheDocument();
    expect(within(bar()).getByRole("link", { name: "Hack Infra Futuro" })).toHaveAttribute(
      "href",
      "?screen=vecino"
    );
  });

  it("frames the map as the application for a viewer with a role", async () => {
    at("?screen=mapa");
    render(<App screens={STUBBED} me={known(["evaluador"])} />);
    expect(await screen.findByText("pantalla mapa")).toBeInTheDocument();
    expect(navLabels()).toEqual(["Casos", "Vista por actor", "Mapa"]);
  });

  it("goes back to the public site from the bar", async () => {
    render(<App screens={STUBBED} me={known(["titular"])} />);
    expect(await screen.findByText("pantalla titular")).toBeInTheDocument();
    const sitio = within(bar()).getByRole("link", { name: "Sitio público" });
    expect(sitio).toHaveAttribute("href", "?screen=inicio");
    fireEvent.click(sitio);
    expect(await screen.findByText("pantalla inicio")).toBeInTheDocument();
    expect(within(bar()).getByRole("link", { name: "Ir a mi espacio" })).toBeInTheDocument();
  });

  it("leaves a development ?rol= role by loading the public site without it", async () => {
    at("?rol=vecino");
    render(<App screens={STUBBED} />);
    expect(await screen.findByText("pantalla vecino")).toBeInTheDocument();
    const sitio = within(bar()).getByRole("link", { name: "Sitio público" });
    expect(sitio).toHaveAttribute("href", "?screen=inicio");
    // Not intercepted: the browser follows the link, and the new address has no ?rol=.
    let followed = false;
    document.addEventListener(
      "click",
      (event) => {
        followed = !event.defaultPrevented;
        event.preventDefault(); // jsdom cannot load another page
      },
      { once: true }
    );
    fireEvent.click(sitio);
    expect(followed).toBe(true);
  });
});
