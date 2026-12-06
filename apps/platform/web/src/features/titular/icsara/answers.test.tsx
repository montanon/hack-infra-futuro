// The titular's answers live on the server (HIF-213): loaded with the ICSARA, saved a pause after
// typing, never lost when a save fails, and an old browser draft moved there once.
import { renderWithQuery } from "@hif/web/testing";
import { fireEvent, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { Case } from "../data";
import { AWAITING, ICSARA } from "../fixtures";
import { IcsaraWorkspace } from "./IcsaraWorkspace";
import { IcsaraSummary } from "./Summary";
import { REPLAY } from "./testData";

const api = vi.hoisted(() => ({
  getCase: vi.fn(),
  listCaseIcsaras: vi.fn(),
  listCaseDocuments: vi.fn(),
  uploadCaseDocument: vi.fn(),
  applyCaseEvent: vi.fn(),
  newIdempotencyKey: vi.fn(() => "key-1"),
  listIcsaraAnswers: vi.fn(),
  saveIcsaraAnswer: vi.fn(),
}));
vi.mock("@/api/client", () => api);
vi.mock("@/api/participation", () => ({
  getCaseParticipation: vi.fn(() => Promise.reject(new Error("sin participación"))),
}));

/** Case 42's answers to ICSARA 7 as the server keeps them. */
let server = new Map<number, string>();
const stored = () =>
  [...server].map(([observation_id, text]) => ({
    observation_id,
    text,
    updated_at: "2026-12-05T15:00:00Z",
  }));

// Where the browser kept case 42's answers to ICSARA 7 before HIF-213.
const oldDraft = ["hif", "titular", "adenda", "42", "7"].join(".");

const show = (current: Case = AWAITING) =>
  renderWithQuery(<IcsaraWorkspace current={current} />);

const box = (chapter: number) =>
  screen.getByRole("textbox", {
    name: `Tu respuesta a la observación 1 (capítulo ${String(chapter)})`,
  });
const type = (chapter: number, text: string) => {
  fireEvent.change(box(chapter), { target: { value: text } });
};

beforeEach(() => {
  for (const fn of Object.values(api)) fn.mockReset();
  window.localStorage.clear();
  server = new Map();
  api.listCaseIcsaras.mockResolvedValue([ICSARA]);
  api.listIcsaraAnswers.mockImplementation(() => Promise.resolve(stored()));
  api.saveIcsaraAnswer.mockImplementation(
    (_case: number, _icsara: number, observation: number, text: string) => {
      if (text.trim() === "") server.delete(observation);
      else server.set(observation, text);
      return Promise.resolve(stored());
    }
  );
});

describe("the titular's answers on the server", () => {
  it("loads the saved answers and counts them", async () => {
    server.set(101, "Se adjunta el trazado.");
    show();

    expect(await screen.findByText("Respondiste 1 de 2")).toBeInTheDocument();
    expect(box(1)).toHaveValue("Se adjunta el trazado.");
    expect(box(2)).toHaveValue("");
    expect(api.listIcsaraAnswers).toHaveBeenCalledWith(42, 7);
  });

  it("saves a pause after typing, one request for many keystrokes", async () => {
    show();
    await screen.findByText("Respondiste 0 de 2");

    type(1, "S");
    type(1, "Se");
    type(1, "Se adjunta.");
    expect(screen.getByText("Respondiste 1 de 2")).toBeInTheDocument();
    expect(screen.getByText("Guardando…")).toBeInTheDocument();
    expect(api.saveIcsaraAnswer).not.toHaveBeenCalled();

    expect(await screen.findByText("Guardado", {}, { timeout: 3000 })).toBeInTheDocument();
    expect(api.saveIcsaraAnswer).toHaveBeenCalledTimes(1);
    expect(api.saveIcsaraAnswer).toHaveBeenCalledWith(42, 7, 101, "Se adjunta.");
  });

  it("keeps the typed text when a save fails, and saves it on retry", async () => {
    show();
    await screen.findByText("Respondiste 0 de 2");
    api.saveIcsaraAnswer.mockRejectedValueOnce(new Error("(HTTP 502)"));

    type(2, "Se corrige.");
    expect(
      await screen.findByText("No se pudo guardar.", {}, { timeout: 3000 })
    ).toBeInTheDocument();
    expect(box(2)).toHaveValue("Se corrige.");
    expect(screen.getByText("Respondiste 1 de 2")).toBeInTheDocument();
    expect(screen.queryByText(/HTTP 502/)).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Reintentar" }));
    expect(await screen.findByText("Guardado")).toBeInTheDocument();
    expect(server.get(102)).toBe("Se corrige.");
    expect(box(2)).toHaveValue("Se corrige.");
  });

  it("saves what was typed when the workspace closes before the pause ends", async () => {
    const first = show();
    await screen.findByText("Respondiste 0 de 2");
    type(1, "Escrito justo antes de salir.");
    first.unmount();

    await waitFor(() => {
      expect(server.get(101)).toBe("Escrito justo antes de salir.");
    });
  });

  it("moves an old browser draft to the server once, without overwriting a saved answer", async () => {
    server.set(102, "Del servidor.");
    window.localStorage.setItem(
      oldDraft,
      JSON.stringify({ "101": "Del navegador.", "102": "Borrador viejo." })
    );
    show();

    expect(await screen.findByText("Respondiste 2 de 2")).toBeInTheDocument();
    expect(box(1)).toHaveValue("Del navegador.");
    expect(box(2)).toHaveValue("Del servidor.");
    await waitFor(() => {
      expect(window.localStorage.getItem(oldDraft)).toBeNull();
    });
    expect(api.saveIcsaraAnswer).toHaveBeenCalledTimes(1);
    expect(server.get(101)).toBe("Del navegador.");
    expect(server.get(102)).toBe("Del servidor.");
  });

  it("never saves on a real expediente, which is read only", async () => {
    window.localStorage.setItem(oldDraft, JSON.stringify({ "101": "Del navegador." }));
    show(REPLAY);

    expect(await screen.findByText("Aclare el trazado.")).toBeInTheDocument();
    await new Promise((resolve) => setTimeout(resolve, 50));
    expect(api.saveIcsaraAnswer).not.toHaveBeenCalled();
  });

  it("says when the saved answers could not be loaded, and offers a retry", async () => {
    api.listIcsaraAnswers.mockRejectedValueOnce(new Error("(HTTP 500)"));
    show();

    expect(await screen.findByText("No se pudieron cargar tus respuestas")).toBeInTheDocument();
    expect(box(1)).toHaveAttribute("readonly");
    fireEvent.click(screen.getByRole("button", { name: "Reintentar" }));
    expect(await screen.findByText("Respondiste 0 de 2")).toBeInTheDocument();
    await waitFor(() => {
      expect(box(1)).not.toHaveAttribute("readonly");
    });
  });

  it("counts the saved answers in Ahora te toca", async () => {
    server.set(101, "Se adjunta.");
    renderWithQuery(<IcsaraSummary current={AWAITING} onAnswer={() => undefined} />);

    expect(
      await screen.findByText("2 observaciones cargadas · 1 respondidas")
    ).toBeInTheDocument();
  });
});
