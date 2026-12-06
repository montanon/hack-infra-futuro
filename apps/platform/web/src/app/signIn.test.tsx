import { render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { App } from "./App";
import type { Screen } from "./screens";
import { rememberReturn } from "./signInReturn";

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
    expect(sessionStorage.getItem("hif.ingresar.return")).toBe("vista");
  });

  it("leaves a signed-out visitor on an open screen", async () => {
    at("?screen=inicio");
    render(<App screens={SCREENS} me={signedOut} />);

    expect(await screen.findByText("pantalla inicio")).toBeInTheDocument();
    expect(sessionStorage.getItem("hif.ingresar.return")).toBeNull();
  });

  it("resumes the deep link once the visitor signs in with a role that sees it", async () => {
    rememberReturn("vista");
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
    expect(screen.getByText("Tu cuenta aún no tiene un rol")).toBeInTheDocument();
  });
});
