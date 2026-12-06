import { renderWithQuery } from "@hif/web/testing";
import { ToastProvider } from "@hif/web/ui";
import { fireEvent, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AWAITING } from "./fixtures";
import { StubFrame } from "./testFrame";
import { TitularScreen } from "./TitularScreen";

const api = vi.hoisted(() => ({
  getCase: vi.fn(),
  getProject: vi.fn(),
  listCaseIcsaras: vi.fn(),
  listCaseDocuments: vi.fn(),
  newIdempotencyKey: vi.fn(() => "key-1"),
}));
vi.mock("@/api/client", () => api);
vi.mock("@/api/participation", () => ({
  getCaseParticipation: vi.fn(() => Promise.reject(new Error("sin participación"))),
}));

function show() {
  return renderWithQuery(
    <ToastProvider>
      <TitularScreen home={<p>El espacio de trabajo</p>} frame={StubFrame} />
    </ToastProvider>
  );
}

describe("TitularScreen", () => {
  beforeEach(() => {
    for (const fn of Object.values(api)) fn.mockReset();
    api.getCase.mockResolvedValue(AWAITING);
    api.listCaseIcsaras.mockResolvedValue([]);
    window.history.replaceState(null, "", "/?screen=titular");
  });

  it("shows the workspace it is given when no case is open", () => {
    show();
    expect(screen.getByText("El espacio de trabajo")).toBeInTheDocument();
    expect(api.getCase).not.toHaveBeenCalled();
  });

  it("opens the case in the address inside the frame, as the titular, and goes back", async () => {
    window.history.replaceState(null, "", "/?screen=titular&caso=42");
    show();

    expect(await screen.findByRole("tab", { name: "Ahora te toca" })).toBeInTheDocument();
    expect(api.getCase).toHaveBeenCalledWith(42, "titular");
    fireEvent.click(screen.getByRole("button", { name: "Mis proyectos" }));
    expect(new URLSearchParams(window.location.search).get("caso")).toBeNull();
    expect(screen.getByText("El espacio de trabajo")).toBeInTheDocument();
  });

  it("follows the address when the workspace opens a case (popstate)", async () => {
    show();
    window.history.pushState(null, "", "/?screen=titular&caso=42");
    window.dispatchEvent(new PopStateEvent("popstate"));

    expect(await screen.findByRole("tab", { name: "Ahora te toca" })).toBeInTheDocument();
  });
});
