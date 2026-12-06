import { render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { App } from "./App";
import type { Screen } from "./screens";
import { RETURN_TTL_MS, rememberReturn } from "./signInReturn";

const SCREENS: Screen[] = [
  { id: "inicio", label: "Inicio", view: () => <p>pantalla inicio</p> },
  { id: "ingresar", label: "Ingresar", view: () => <p>pantalla ingresar</p> },
  { id: "vecino", label: "Vecino", view: () => <p>pantalla vecino</p>, roles: ["vecino"] },
  {
    id: "evaluador",
    label: "Evaluador",
    view: () => <p>pantalla evaluador</p>,
    roles: ["evaluador"],
  },
  {
    id: "vista",
    label: "Vista",
    view: () => <p>pantalla vista</p>,
    roles: ["evaluador", "vecino"],
  },
];

const signedOut = { status: "signedOut" as const };
const known = (groups: string[]) => ({ status: "known" as const, groups });

function at(search: string) {
  window.history.replaceState(null, "", `/${search}`);
}
const screenInAddress = () => new URLSearchParams(window.location.search).get("screen");

beforeEach(() => {
  sessionStorage.clear();
});
afterEach(() => {
  at("");
});

describe("signing in", () => {
  it("sends a signed-out visitor who opens a gated screen to ingresar, keeping the screen", async () => {
    at("?screen=vista");
    render(<App screens={SCREENS} me={signedOut} />);

    expect(await screen.findByText("pantalla ingresar")).toBeInTheDocument();
    expect(screenInAddress()).toBe("ingresar");
    expect(sessionStorage.getItem("hif.ingresar.return")).toContain('"to":"?screen=vista"');
  });

  it("resumes the whole deep link, its own parameters included, after sign-in", async () => {
    at("?screen=vista&caso=123#obs");
    const { unmount } = render(<App screens={SCREENS} me={signedOut} />);
    expect(await screen.findByText("pantalla ingresar")).toBeInTheDocument();
    unmount();

    at(""); // Cognito sends the browser back to the root
    render(<App screens={SCREENS} me={known(["vecino"])} />);

    expect(await screen.findByText("pantalla vista")).toBeInTheDocument();
    const address = new URLSearchParams(window.location.search);
    expect(address.get("screen")).toBe("vista");
    expect(address.get("caso")).toBe("123");
    expect(window.location.hash).toBe("#obs");
  });

  it("drops a deep link from a sign-in abandoned long ago, and goes home from ingresar", async () => {
    rememberReturn("?screen=vista", Date.now() - RETURN_TTL_MS - 1);
    at("?screen=inicio");
    render(<App screens={SCREENS} me={known(["vecino"])} />);

    expect(await screen.findByText("pantalla inicio")).toBeInTheDocument();
    expect(sessionStorage.getItem("hif.ingresar.return")).toBeNull();
  });

  it("takes a role to its home when the kept deep link is not theirs", async () => {
    rememberReturn("?screen=evaluador");
    at("");
    render(<App screens={SCREENS} me={known(["vecino"])} />);

    expect(await screen.findByText("pantalla vecino")).toBeInTheDocument();
  });

  it("leaves a signed-out visitor on an open screen", async () => {
    at("?screen=inicio");
    render(<App screens={SCREENS} me={signedOut} />);

    expect(await screen.findByText("pantalla inicio")).toBeInTheDocument();
    expect(sessionStorage.getItem("hif.ingresar.return")).toBeNull();
  });

  it("resumes the deep link once the visitor signs in with a role that sees it", async () => {
    rememberReturn("?screen=vista");
    at("");
    render(<App screens={SCREENS} me={known(["vecino"])} />);

    expect(await screen.findByText("pantalla vista")).toBeInTheDocument();
    expect(sessionStorage.getItem("hif.ingresar.return")).toBeNull();
  });

  it.each([
    ["vecino", "pantalla vecino"],
    ["evaluador", "pantalla evaluador"],
  ])("takes a %s who signed in from ingresar to their home", async (group, home) => {
    rememberReturn("");
    at("");
    render(<App screens={SCREENS} me={known([group])} />);

    expect(await screen.findByText(home)).toBeInTheDocument();
  });

  it("takes a signed-in user who opens ingresar to their home", async () => {
    at("?screen=ingresar");
    render(<App screens={SCREENS} me={known(["evaluador"])} />);

    expect(await screen.findByText("pantalla evaluador")).toBeInTheDocument();
  });

  it("does not move a signed-in user who opened a screen directly", async () => {
    at("?screen=inicio");
    render(<App screens={SCREENS} me={known(["evaluador"])} />);

    expect(await screen.findByText("pantalla inicio")).toBeInTheDocument();
  });

  it("keeps a user with no role on ingresar, where they read what to do", async () => {
    rememberReturn("");
    at("?screen=ingresar");
    render(<App screens={SCREENS} me={known([])} />);

    expect(await screen.findByText("pantalla ingresar")).toBeInTheDocument();
    // ingresar's own page says it; the shell does not repeat it above.
    expect(screen.queryByText("Tu cuenta aún no tiene un rol")).not.toBeInTheDocument();
  });
});
