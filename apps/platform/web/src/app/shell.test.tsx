import { fireEvent, render, screen, within } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type * as Auth from "@/features/auth";
import type { Groups } from "@/features/auth";

import { App } from "./App";
import { Ingresar } from "./Ingresar";
import { SCREENS, type Screen } from "./screens";
import { DEMO_ROLE_KEY } from "./useRole";

// How this deploy signs people in: by default the API cannot be reached (no session, as before);
// the demo tests switch it to dev auth, where /api/me knows the dev user but no role group.
const api = vi.hoisted((): { mode: "none" | "dev" } => ({ mode: "none" }));
vi.mock("@/api/client", async (importOriginal) => ({
  ...(await importOriginal<Record<string, unknown>>()),
  getAuthConfig: () =>
    api.mode === "dev"
      ? Promise.resolve({ mode: "dev", email: "dev@example.org" })
      : Promise.reject(new Error("no API in this test")),
  getMe: () => Promise.resolve({ sub: "dev", email: "dev@example.org", groups: [] }),
}));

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
  sessionStorage.clear();
  api.mode = "none";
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
    expect(bell()).not.toBeInTheDocument();
    expect(within(bar()).getByRole("link", { name: "Territoria" })).toHaveAttribute(
      "href",
      "?screen=vecino"
    );
  });

  it("frames the map as the application for a viewer with a role", async () => {
    at("?screen=mapa");
    render(<App screens={STUBBED} me={known(["evaluador"])} />);
    expect(await screen.findByText("pantalla mapa")).toBeInTheDocument();
    expect(navLabels()).toEqual(["Casos", "Vista por actor", "Guía de revisión", "Mapa"]);
  });

  it("has no 'Sitio público' link and no bell in the bar", async () => {
    render(<App screens={STUBBED} me={known(["titular"])} />);
    expect(await screen.findByText("pantalla titular")).toBeInTheDocument();
    expect(within(bar()).queryByRole("link", { name: "Sitio público" })).not.toBeInTheDocument();
    expect(bell()).not.toBeInTheDocument();
  });
});

describe("demo mode (the API's auth in dev mode)", () => {
  /** The real screens, stubbed, with the real sign-in page. */
  const WITH_INGRESAR: Screen[] = STUBBED.map((s) =>
    s.id === "ingresar" ? { ...s, view: Ingresar } : s
  );

  it("enters as a role from ingresar, straight to its home, and keeps it for the tab", async () => {
    api.mode = "dev";
    at("?screen=ingresar");
    render(<App screens={WITH_INGRESAR} />);
    fireEvent.click(await screen.findByRole("button", { name: "Entrar como titular" }));

    expect(await screen.findByText("pantalla titular")).toBeInTheDocument();
    expect(sessionStorage.getItem(DEMO_ROLE_KEY)).toBe("titular");
    expect(new URLSearchParams(window.location.search).has("rol")).toBe(false);
  });

  it("keeps the demo role across a navigation with no ?rol= in the address", async () => {
    api.mode = "dev";
    sessionStorage.setItem(DEMO_ROLE_KEY, "evaluador");
    at("?screen=mapa");
    render(<App screens={STUBBED} />);
    expect(await screen.findByText("pantalla mapa")).toBeInTheDocument();
    expect(await screen.findByRole("link", { name: "Casos" })).toBeInTheDocument();
    expect(navLabels()).toEqual(["Casos", "Vista por actor", "Guía de revisión", "Mapa"]);
  });

  it("still takes ?rol= from the address, and keeps it", async () => {
    api.mode = "dev";
    at("?rol=vecino");
    render(<App screens={STUBBED} />);
    expect(await screen.findByText("pantalla vecino")).toBeInTheDocument();
    expect(sessionStorage.getItem(DEMO_ROLE_KEY)).toBe("vecino");
  });

  it("ignores a kept demo role and ?rol= when the API is not in dev mode", async () => {
    sessionStorage.setItem(DEMO_ROLE_KEY, "evaluador");
    at("?screen=inicio&rol=evaluador");
    render(<App screens={STUBBED} me={known(["vecino"])} />);
    expect(await screen.findByText("pantalla inicio")).toBeInTheDocument();
    fireEvent.click(within(bar()).getByRole("link", { name: "Ir a mi espacio" }));
    expect(await screen.findByText("pantalla vecino")).toBeInTheDocument();
  });

  it("shows the role switch as a segmented control: the current role pressed, the case kept", async () => {
    api.mode = "dev";
    sessionStorage.setItem(DEMO_ROLE_KEY, "titular");
    at("?screen=titular&caso=41");
    render(<App screens={STUBBED} />);
    expect(await screen.findByText("pantalla titular")).toBeInTheDocument();
    const roles = within(bar()).getByRole("group", { name: "Ver como" });
    expect(within(roles).getByRole("button", { name: "Titular" })).toHaveAttribute(
      "aria-pressed",
      "true"
    );
    expect(within(roles).getByRole("button", { name: "Titular" })).toHaveAttribute(
      "aria-current",
      "true"
    );
    expect(within(roles).getByRole("button", { name: "Evaluador" })).toHaveAttribute(
      "aria-pressed",
      "false"
    );
    expect(within(bar()).queryByText(/DEMO/)).not.toBeInTheDocument();
    fireEvent.click(within(roles).getByRole("button", { name: "Evaluador" }));

    expect(await screen.findByText("pantalla evaluador")).toBeInTheDocument();
    expect(sessionStorage.getItem(DEMO_ROLE_KEY)).toBe("evaluador");
    const address = new URLSearchParams(window.location.search);
    expect(address.get("screen")).toBe("evaluador");
    expect(address.get("caso")).toBe("41");
    const after = within(bar()).getByRole("group", { name: "Ver como" });
    expect(within(after).getByRole("button", { name: "Evaluador" })).toHaveAttribute(
      "aria-current",
      "true"
    );
  });

  it("clicking 'Evaluador' in the role switch makes the evaluador the role and keeps ?caso=", async () => {
    api.mode = "dev";
    sessionStorage.setItem(DEMO_ROLE_KEY, "vecino");
    at("?screen=vecino&caso=12");
    render(<App screens={STUBBED} />);
    expect(await screen.findByText("pantalla vecino")).toBeInTheDocument();
    const roles = within(bar()).getByRole("group", { name: "Ver como" });
    fireEvent.click(within(roles).getByRole("button", { name: "Evaluador" }));

    expect(await screen.findByText("pantalla evaluador")).toBeInTheDocument();
    expect(sessionStorage.getItem(DEMO_ROLE_KEY)).toBe("evaluador");
    expect(new URLSearchParams(window.location.search).get("caso")).toBe("12");
  });

  it("switches role over a ?rol= link, which no longer wins", async () => {
    api.mode = "dev";
    at("?screen=vecino&rol=vecino&caso=7");
    render(<App screens={STUBBED} />);
    expect(await screen.findByText("pantalla vecino")).toBeInTheDocument();
    fireEvent.click(within(bar()).getByRole("button", { name: "Titular" }));

    expect(await screen.findByText("pantalla titular")).toBeInTheDocument();
    expect(sessionStorage.getItem(DEMO_ROLE_KEY)).toBe("titular");
    expect(new URLSearchParams(window.location.search).has("rol")).toBe(false);
    expect(new URLSearchParams(window.location.search).get("caso")).toBe("7");
  });

  it("shows no role switch outside demo mode", async () => {
    at("?screen=vecino&caso=7");
    render(<App screens={STUBBED} me={known(["vecino"])} />);
    expect(await screen.findByText("pantalla vecino")).toBeInTheDocument();
    expect(within(bar()).queryByRole("group", { name: "Ver como" })).not.toBeInTheDocument();
  });

  it("leaves the demo role from 'Salir', back to ingresar to pick another", async () => {
    api.mode = "dev";
    sessionStorage.setItem(DEMO_ROLE_KEY, "titular");
    render(<App screens={STUBBED} />);
    expect(await screen.findByText("pantalla titular")).toBeInTheDocument();
    fireEvent.click(within(bar()).getByRole("button", { name: "Salir" }));

    expect(await screen.findByText("pantalla ingresar")).toBeInTheDocument();
    expect(sessionStorage.getItem(DEMO_ROLE_KEY)).toBeNull();
  });
});
