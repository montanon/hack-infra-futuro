// The titular's answers live on the server (HIF-213): loaded with the ICSARA, saved a pause after
// typing, kept in the browser too so a failed save loses nothing, and a browser draft the server
// lacks sent there once.
import { renderWithQuery } from "@hif/web/testing";
import { fireEvent, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { Case } from "../data";
import { AWAITING, ICSARA } from "../fixtures";
import { IcsaraWorkspace } from "./IcsaraWorkspace";
import { IcsaraSummary } from "./Summary";
import { FILED, REPLAY } from "./testData";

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

// Where the browser keeps its copy of case 42's answers to ICSARA 7.
const localCopy = ["hif", "titular", "adenda", "42", "7"].join(".");

const show = (current: Case = AWAITING) => renderWithQuery(<IcsaraWorkspace current={current} />);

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

  it("sends a browser draft the server lacks, once, without overwriting a saved answer", async () => {
    server.set(102, "Del servidor.");
    window.localStorage.setItem(
      localCopy,
      JSON.stringify({ "101": "Del navegador.", "102": "Borrador viejo." })
    );
    const first = show();

    expect(await screen.findByText("Respondiste 2 de 2")).toBeInTheDocument();
    expect(box(1)).toHaveValue("Del navegador.");
    expect(box(2)).toHaveValue("Del servidor.");
    await waitFor(() => {
      expect(server.get(101)).toBe("Del navegador.");
    });
    expect(server.get(102)).toBe("Del servidor.");
    first.unmount();

    show();
    expect(await screen.findByText("Respondiste 2 de 2")).toBeInTheDocument();
    await new Promise((resolve) => setTimeout(resolve, 50));
    expect(api.saveIcsaraAnswer).toHaveBeenCalledTimes(1);
    expect(api.saveIcsaraAnswer).toHaveBeenCalledWith(42, 7, 101, "Del navegador.");
  });

  it("keeps every edit in the browser, so a failed save is sent on the next visit", async () => {
    api.saveIcsaraAnswer.mockRejectedValue(new Error("(HTTP 502)"));
    const first = show();
    await screen.findByText("Respondiste 0 de 2");
    type(1, "Se adjunta.");
    expect(JSON.parse(window.localStorage.getItem(localCopy) ?? "{}")).toEqual({
      "101": "Se adjunta.",
    });
    expect(
      await screen.findByText("No se pudo guardar.", {}, { timeout: 3000 })
    ).toBeInTheDocument();
    first.unmount();

    api.saveIcsaraAnswer.mockImplementation((_c: number, _i: number, o: number, t: string) => {
      server.set(o, t);
      return Promise.resolve(stored());
    });
    show();
    expect(await screen.findByText("Respondiste 1 de 2")).toBeInTheDocument();
    await waitFor(() => {
      expect(server.get(101)).toBe("Se adjunta.");
    });
  });

  it("sends an edit to a saved answer whose save failed, on the next visit", async () => {
    server.set(101, "A");
    api.saveIcsaraAnswer.mockRejectedValue(new Error("(HTTP 502)"));
    const first = show();
    await screen.findByText("Respondiste 1 de 2");
    type(1, "A + anexo");
    expect(
      await screen.findByText("No se pudo guardar.", {}, { timeout: 3000 })
    ).toBeInTheDocument();
    first.unmount();

    api.saveIcsaraAnswer.mockImplementation((_c: number, _i: number, o: number, t: string) => {
      server.set(o, t);
      return Promise.resolve(stored());
    });
    show();
    await screen.findByText("Respondiste 1 de 2");
    expect(box(1)).toHaveValue("A + anexo");
    await waitFor(() => {
      expect(server.get(101)).toBe("A + anexo");
    });
  });

  it("caps an answer at 20.000 characters and keeps a text the server refuses as too long", async () => {
    api.saveIcsaraAnswer.mockRejectedValue(new Error("No se pudo guardar (HTTP 422)"));
    show();
    await screen.findByText("Respondiste 0 de 2");
    expect(box(1)).toHaveAttribute("maxlength", "20000");

    type(1, "Demasiado largo para el servidor.");
    expect(
      await screen.findByText(/supera los 20.000 caracteres/, {}, { timeout: 3000 })
    ).toBeInTheDocument();
    expect(
      screen.getByText("Una respuesta es demasiado larga y no se guardó.")
    ).toBeInTheDocument();
    expect(box(1)).toHaveValue("Demasiado largo para el servidor.");
    expect(screen.queryByText(/HTTP 422/)).not.toBeInTheDocument();
  });

  it("shows the browser's copy, read only, when the saved answers cannot be loaded", async () => {
    api.listIcsaraAnswers.mockRejectedValue(new Error("(HTTP 500)"));
    window.localStorage.setItem(localCopy, JSON.stringify({ "101": "Del navegador." }));
    show();

    expect(await screen.findByText("No se pudieron cargar tus respuestas")).toBeInTheDocument();
    expect(box(1)).toHaveValue("Del navegador.");
    expect(box(1)).toHaveAttribute("readonly");
  });

  it("never saves on a real expediente, which is read only", async () => {
    window.localStorage.setItem(localCopy, JSON.stringify({ "101": "Del navegador." }));
    show(REPLAY);

    expect(await screen.findByText("Aclare el trazado.")).toBeInTheDocument();
    await new Promise((resolve) => setTimeout(resolve, 50));
    expect(api.saveIcsaraAnswer).not.toHaveBeenCalled();
  });

  it("never sends a kept draft once the Adenda is filed: the server takes no more answers", async () => {
    window.localStorage.setItem(localCopy, JSON.stringify({ "101": "Del navegador." }));
    show(FILED);

    expect(await screen.findByText("Aclare el trazado.")).toBeInTheDocument();
    await new Promise((resolve) => setTimeout(resolve, 50));
    expect(api.saveIcsaraAnswer).not.toHaveBeenCalled();
    expect(screen.queryByText("No se pudo guardar.")).not.toBeInTheDocument();
  });

  it("says the answers are closed when the server refuses a save (409), with no retry", async () => {
    api.saveIcsaraAnswer.mockRejectedValue(
      new Error("Could not save the answer to observation 101 (HTTP 409)")
    );
    show();
    await screen.findByText("Respondiste 0 de 2");
    type(1, "Tarde.");

    expect(
      await screen.findByText(/ya no recibe respuestas/, {}, { timeout: 3000 })
    ).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Reintentar" })).not.toBeInTheDocument();
    expect(box(1)).toHaveValue("Tarde.");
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

  it("counts the browser's copy in Ahora te toca when the server cannot be read", async () => {
    api.listIcsaraAnswers.mockRejectedValue(new Error("(HTTP 500)"));
    window.localStorage.setItem(localCopy, JSON.stringify({ "102": "Del navegador." }));
    renderWithQuery(<IcsaraSummary current={AWAITING} onAnswer={() => undefined} />);

    expect(await screen.findByText("2 observaciones cargadas · 1 respondidas")).toBeInTheDocument();
  });

  it("counts the saved answers in Ahora te toca", async () => {
    server.set(101, "Se adjunta.");
    renderWithQuery(<IcsaraSummary current={AWAITING} onAnswer={() => undefined} />);

    expect(await screen.findByText("2 observaciones cargadas · 1 respondidas")).toBeInTheDocument();
  });
});
