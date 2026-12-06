import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { lazy } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { QueryClient } from "@hif/web/query";
import { useToast } from "@hif/web/ui";

import { App } from "./App";
import type { Screen } from "./screens";

// By default the API cannot be reached (no session); the ?rol= tests switch it to dev auth.
const api = vi.hoisted((): { mode: "none" | "dev" } => ({ mode: "none" }));
vi.mock("@/api/client", async (importOriginal) => ({
  ...(await importOriginal<Record<string, unknown>>()),
  getAuthConfig: () =>
    api.mode === "dev"
      ? Promise.resolve({ mode: "dev", email: "dev@example.org" })
      : Promise.reject(new Error("no API in this test")),
  getMe: () => Promise.resolve({ sub: "dev", email: "dev@example.org", groups: [] }),
}));

const known = (groups: string[]) => ({ status: "known" as const, groups });

const SCREENS: Screen[] = [
  { id: "uno", label: "Uno", view: () => <p>pantalla uno</p> },
  { id: "dos", label: "Dos", view: () => <p>pantalla dos</p> },
];

function at(search: string) {
  window.history.replaceState(null, "", `/${search}`);
}

afterEach(() => {
  at("");
  sessionStorage.clear();
  api.mode = "none";
});

describe("App", () => {
  it("frames the screen in the shell with the screen list", async () => {
    render(<App screens={SCREENS} />);
    expect(screen.getByRole("banner")).toBeInTheDocument();
    const nav = screen.getByRole("navigation", { name: "Pantallas" });
    expect(
      within(nav)
        .getAllByRole("link")
        .map((l) => l.textContent)
    ).toEqual(["Uno", "Dos"]);
    expect(await screen.findByText("pantalla uno")).toBeInTheDocument();
  });

  it("opens the screen the address names, so a reload keeps it", async () => {
    at("?screen=dos");
    render(<App screens={SCREENS} />);
    expect(await screen.findByText("pantalla dos")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Dos" })).toHaveAttribute("aria-current", "page");
  });

  it("starts the opened screen's data before its view has loaded, and only that screen's", () => {
    const prefetchUno = vi.fn<(client: QueryClient) => Promise<void>>(() => Promise.resolve());
    const prefetchDos = vi.fn<(client: QueryClient) => Promise<void>>(() => Promise.resolve());
    // A view that never resolves: the prefetch must not wait for the screen's chunk (HIF-247).
    const neverLoads = lazy(() => new Promise<{ default: () => null }>(() => undefined));
    at("?screen=dos");
    render(
      <App
        screens={[
          { id: "uno", label: "Uno", view: () => <p>pantalla uno</p>, prefetch: prefetchUno },
          { id: "dos", label: "Dos", view: neverLoads, prefetch: prefetchDos },
        ]}
      />
    );
    expect(prefetchDos).toHaveBeenCalledTimes(1);
    // The app's own query client, where the screen's query will find the answer.
    expect(typeof prefetchDos.mock.calls[0]?.[0].getQueryData).toBe("function");
    expect(prefetchUno).not.toHaveBeenCalled();
  });

  it("falls back to the first screen for an unknown id", async () => {
    at("?screen=nope");
    render(<App screens={SCREENS} />);
    expect(await screen.findByText("pantalla uno")).toBeInTheDocument();
  });

  it("keeps the address's other parameters and hash when it switches screens", async () => {
    at("?screen=uno&proyecto=42#etapas");
    render(<App screens={SCREENS} />);
    fireEvent.click(screen.getByRole("link", { name: "Dos" }));
    expect(await screen.findByText("pantalla dos")).toBeInTheDocument();
    const address = new URL(window.location.href);
    expect(address.searchParams.get("screen")).toBe("dos");
    expect(address.searchParams.get("proyecto")).toBe("42");
    expect(address.hash).toBe("#etapas");
  });

  it("adds no history entry when the current screen is chosen again", () => {
    at("?screen=uno");
    render(<App screens={SCREENS} />);
    const before = window.history.length;
    fireEvent.click(screen.getByRole("link", { name: "Uno" }));
    expect(window.history.length).toBe(before);
  });

  describe("role gating", () => {
    const GATED: Screen[] = [
      ...SCREENS,
      { id: "vecino", label: "Vecino", view: () => <p>pantalla vecino</p>, roles: ["vecino"] },
      {
        id: "evaluador",
        label: "Evaluador",
        view: () => <p>pantalla evaluador</p>,
        roles: ["evaluador"],
      },
    ];
    const navLabels = () =>
      within(screen.getByRole("navigation", { name: "Pantallas" }))
        .getAllByRole("link")
        .map((l) => l.textContent);

    it("shows a signed-in user with no role group the public site, with no notice", () => {
      // ingresar explains the missing role; the public site does not nag about it.
      render(<App screens={GATED} me={known(["dev"])} />);
      expect(screen.queryByText("Tu cuenta aún no tiene un rol")).not.toBeInTheDocument();
      expect(navLabels()).toEqual(["Uno", "Dos"]);
    });

    it("shows no role notice to a signed-out user or one with a role", () => {
      const { unmount } = render(<App screens={GATED} />);
      expect(screen.queryByText("Tu cuenta aún no tiene un rol")).not.toBeInTheDocument();
      unmount();
      render(<App screens={GATED} me={known(["vecino"])} />);
      expect(screen.queryByText("Tu cuenta aún no tiene un rol")).not.toBeInTheDocument();
    });

    it("shows a signed-out user only the ungated screens", () => {
      render(<App screens={GATED} />);
      expect(navLabels()).toEqual(["Uno", "Dos"]);
    });

    it("opens a user in a role's Cognito group (MeOut.groups) on that role's screens", () => {
      render(<App screens={GATED} me={known(["operators", "evaluador"])} />);
      expect(navLabels()).toEqual(["Evaluador"]);
    });

    it("opens another role's screen link on the user's own home, keeping the case", async () => {
      // A notice link names the screen the server guessed; the reader's group decides.
      at("?screen=evaluador&caso=7");
      render(<App screens={GATED} me={known(["vecino"])} />);
      expect(await screen.findByText("pantalla vecino")).toBeInTheDocument();
      expect(screen.queryByText("pantalla evaluador")).not.toBeInTheDocument();
      expect(new URLSearchParams(window.location.search).get("caso")).toBe("7");
    });

    it("leaves a screen the user lost access to when the groups change", async () => {
      at("?screen=vecino");
      const { rerender } = render(<App screens={GATED} me={known(["vecino"])} />);
      expect(await screen.findByText("pantalla vecino")).toBeInTheDocument();
      rerender(<App screens={GATED} me={known([])} />);
      expect(await screen.findByText("pantalla uno")).toBeInTheDocument();
    });

    it("opens a shared link to a role's screen once the groups arrive after the first render", async () => {
      at("?screen=vecino");
      const { rerender } = render(<App screens={GATED} me={{ status: "loading" }} />);
      expect(await screen.findByText("pantalla uno")).toBeInTheDocument();
      rerender(<App screens={GATED} me={known(["vecino"])} />);
      expect(await screen.findByText("pantalla vecino")).toBeInTheDocument();
    });

    it("says the role could not be loaded when GET /api/me fails", () => {
      render(<App screens={GATED} me={{ status: "failed" }} />);
      expect(screen.getByRole("alert")).toHaveTextContent("No pudimos cargar tu rol");
      expect(navLabels()).toEqual(["Uno", "Dos"]);
    });

    it("shows no notice while signed out or while /api/me loads", () => {
      const { rerender } = render(<App screens={GATED} me={{ status: "signedOut" }} />);
      rerender(<App screens={GATED} me={{ status: "loading" }} />);
      expect(
        screen.queryByText(/Tu cuenta aún no tiene un rol|No pudimos cargar tu rol/)
      ).not.toBeInTheDocument();
    });

    it("takes ?rol= as a role when the API's auth is in dev mode", async () => {
      api.mode = "dev";
      at("?rol=evaluador");
      render(<App screens={GATED} />);
      expect(await screen.findByRole("link", { name: "Evaluador" })).toBeInTheDocument();
      expect(navLabels()).toEqual(["Evaluador"]);
    });

    it("ignores ?rol= when the API signs people in for real, even in a development build", () => {
      at("?rol=evaluador");
      render(<App screens={GATED} me={known(["vecino"])} />);
      expect(navLabels()).toEqual(["Vecino"]);
    });
  });

  it("gives every screen toasts", async () => {
    function Toasty() {
      const toast = useToast();
      return (
        <button
          type="button"
          onClick={() => {
            toast({ tone: "success", title: "Listo" });
          }}
        >
          avisar
        </button>
      );
    }
    render(<App screens={[{ id: "uno", label: "Uno", view: Toasty }]} />);
    fireEvent.click(await screen.findByRole("button", { name: "avisar" }));
    expect(await screen.findByText("Listo")).toBeInTheDocument();
  });

  it("switches screens from the nav without a reload, and Back returns", async () => {
    render(<App screens={SCREENS} />);
    fireEvent.click(screen.getByRole("link", { name: "Dos" }));
    expect(await screen.findByText("pantalla dos")).toBeInTheDocument();
    expect(window.location.search).toBe("?screen=dos");
    act(() => {
      at("");
      window.dispatchEvent(new PopStateEvent("popstate"));
    });
    expect(await screen.findByText("pantalla uno")).toBeInTheDocument();
  });
});
