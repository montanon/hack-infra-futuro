import { renderWithQuery } from "@hif/web/testing";
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { Case } from "../data";
import { AWAITING, ICSARA, IN_REVIEW, UPLOADED } from "../fixtures";
import { renderCase } from "../testRender";
import { IcsaraWorkspace } from "./IcsaraWorkspace";
import { IcsaraSummary } from "./Summary";
import { ADMITTED, FILED, REPLAY, SECOND_ROUND, bigIcsara } from "./testData";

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

const EXPEDIENTE = "https://seia.sea.gob.cl/expediente/ficha/fichaPrincipal.php?id_expediente=1";

/** The answers the server keeps, by observation id (HIF-213). */
let server = new Map<number, string>();
const stored = () =>
  [...server].map(([observation_id, text]) => ({
    observation_id,
    text,
    updated_at: "2026-12-05T15:00:00Z",
  }));

function show(current: Case = AWAITING) {
  return renderWithQuery(<IcsaraWorkspace current={current} />);
}

function pdf(name = "Adenda 1.pdf") {
  return new File(["%PDF-1.7"], name, { type: "application/pdf" });
}

const answerBoxes = () => screen.queryAllByRole("textbox", { name: /Tu respuesta/ });
const answerTo = (n: number) =>
  screen.getByRole("textbox", {
    name: new RegExp(`^Tu respuesta a la observación ${String(n)} \\(`),
  });
const answer = (n: number, text: string) => {
  fireEvent.change(answerTo(n), { target: { value: text } });
};
const chapters = () => screen.getByRole("navigation", { name: "Capítulos del ICSARA" });
const fileButton = () => screen.getByRole("button", { name: "Presentar la Adenda" });

beforeEach(() => {
  for (const fn of Object.values(api)) fn.mockReset();
  api.newIdempotencyKey.mockReturnValue("key-1");
  window.localStorage.clear();
  server = new Map();
  api.listIcsaraAnswers.mockImplementation(() => Promise.resolve(stored()));
  api.saveIcsaraAnswer.mockImplementation(
    (_case: number, _icsara: number, observation: number, text: string) => {
      if (text.trim() === "") server.delete(observation);
      else server.set(observation, text);
      return Promise.resolve(stored());
    }
  );
});

describe("the ICSARA workspace", () => {
  it("is not shown before the SEA issues an ICSARA, even when the project has real ones", async () => {
    api.listCaseIcsaras.mockResolvedValue([bigIcsara()]);
    show(ADMITTED);

    expect(
      await screen.findByText("El SEA aún no emite un ICSARA en este caso")
    ).toBeInTheDocument();
    expect(answerBoxes()).toHaveLength(0);
    expect(screen.queryByRole("button", { name: "Presentar la Adenda" })).not.toBeInTheDocument();
  });

  it("counts the answers out of every observation", async () => {
    api.listCaseIcsaras.mockResolvedValue([bigIcsara()]);
    show();

    expect(await screen.findByText("Respondiste 0 de 346")).toBeInTheDocument();
    answer(1, "Se adjunta el trazado.");
    answer(2, "Se corrige.");
    answer(2, "   ");
    expect(screen.getByText("Respondiste 1 de 346")).toBeInTheDocument();
  });

  it("shows 25 observations a page, never all 346 answer boxes at once", async () => {
    api.listCaseIcsaras.mockResolvedValue([bigIcsara()]);
    show();

    await screen.findByText("Respondiste 0 de 346");
    expect(answerBoxes()).toHaveLength(25);
    expect(screen.getByText("Página 1 de 14")).toBeInTheDocument();
    expect(screen.getByText("Texto de la observación 1.")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Siguiente" }));
    expect(screen.getByText("Página 2 de 14")).toBeInTheDocument();
    expect(answerBoxes()[0]).toHaveAccessibleName(/^Tu respuesta a la observación 26 \(/);
    expect(screen.queryByText("Texto de la observación 1.")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Anterior" })).toBeEnabled();
  });

  it("lists the chapters with answered over total, and shows only the chosen one", async () => {
    api.listCaseIcsaras.mockResolvedValue([bigIcsara()]);
    show();
    await screen.findByText("Respondiste 0 de 346");
    answer(1, "Respuesta.");

    const nav = chapters();
    const first = within(nav).getByRole("button", { name: /Capítulo I · Descripción/ });
    expect(first).toHaveTextContent("1/48");
    expect(within(nav).getByRole("button", { name: /Todos los capítulos/ })).toHaveTextContent(
      "1/346"
    );

    fireEvent.click(within(nav).getByRole("button", { name: /Capítulo II · Línea de base/ }));
    expect(within(nav).getByRole("button", { name: /Capítulo II · Línea/ })).toHaveAttribute(
      "aria-current",
      "true"
    );
    expect(screen.getByText("Página 1 de 4")).toBeInTheDocument();
    expect(answerBoxes()[0]).toHaveAccessibleName(/^Tu respuesta a la observación 49 \(/);
    expect(screen.queryByText("Texto de la observación 1.")).not.toBeInTheDocument();
  });

  it("filters by answered or not and searches the text, keeping a box while it is typed in", async () => {
    api.listCaseIcsaras.mockResolvedValue([bigIcsara()]);
    show();
    await screen.findByText("Respondiste 0 de 346");
    answer(3, "Respuesta.");

    fireEvent.click(screen.getByRole("button", { name: "Respondidas (1)" }));
    expect(answerBoxes()).toHaveLength(1);
    expect(answerBoxes()[0]).toHaveAccessibleName(/^Tu respuesta a la observación 3 \(/);

    fireEvent.click(screen.getByRole("button", { name: "Sin responder (345)" }));
    expect(answerBoxes()[0]).toHaveAccessibleName(/^Tu respuesta a la observación 1 \(/);
    answer(1, "Ahora sí.");
    // The box being answered does not jump away under the cursor.
    expect(answerTo(1)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Todas" }));
    fireEvent.change(screen.getByRole("searchbox", { name: "Buscar en las observaciones" }), {
      target: { value: "observacion 300" },
    });
    expect(answerBoxes()).toHaveLength(1);
    expect(answerBoxes()[0]).toHaveAccessibleName(/^Tu respuesta a la observación 300 \(/);
  });

  it("keeps the answers across a reload", async () => {
    api.listCaseIcsaras.mockResolvedValue([bigIcsara()]);
    const first = show();
    await screen.findByText("Respondiste 0 de 346");
    answer(1, "Se adjunta el trazado.");
    first.unmount();
    await waitFor(() => {
      expect(server.get(1001)).toBe("Se adjunta el trazado.");
    });

    show();
    expect(await screen.findByText("Respondiste 1 de 346")).toBeInTheDocument();
    expect(answerTo(1)).toHaveValue("Se adjunta el trazado.");
  });

  it("files the Adenda with its PDF and keeps the answers afterwards", async () => {
    api.listCaseIcsaras.mockResolvedValue([bigIcsara()]);
    api.uploadCaseDocument.mockResolvedValue({ ...UPLOADED, kind: "adenda" });
    api.applyCaseEvent.mockResolvedValue({ ok: true, case: IN_REVIEW });
    const first = show();
    await screen.findByText("Respondiste 0 de 346");
    answer(1, "Se adjunta el trazado.");

    expect(fileButton()).toBeDisabled();
    expect(
      screen.getByText("Adjunta el PDF de la Adenda: lo pedimos para presentarla.")
    ).toBeInTheDocument();
    const adenda = pdf();
    fireEvent.change(screen.getByLabelText("PDF de la Adenda"), { target: { files: [adenda] } });
    expect(fileButton()).toBeEnabled();
    expect(screen.getByText(/Quedan 345 observaciones sin respuesta/)).toBeInTheDocument();
    fireEvent.click(fileButton());

    expect(await screen.findByText("Adenda presentada")).toBeInTheDocument();
    expect(api.uploadCaseDocument).toHaveBeenCalledWith(42, adenda, "Adenda 1.pdf", "adenda");
    expect(api.applyCaseEvent).toHaveBeenCalledWith(42, {
      event: "file_adenda",
      actor: "titular",
      idempotency_key: "key-1",
    });
    expect(screen.getByText("Respondiste 1 de 346")).toBeInTheDocument();
    first.unmount();
    await waitFor(() => {
      expect(Object.fromEntries(server)).toEqual({ 1001: "Se adjunta el trazado." });
    });

    // Back later, the case now in review: the answers are still there, read only.
    show(FILED);
    expect(await screen.findByText("Respondiste 1 de 346")).toBeInTheDocument();
    expect(answerTo(1)).toHaveValue("Se adjunta el trazado.");
    expect(answerTo(1)).toHaveAttribute("readonly");
    expect(fileButton()).toBeDisabled();
    expect(screen.getByText("Ya presentaste la Adenda de este ICSARA.")).toBeInTheDocument();
  });

  it("disables filing with the reason when the case's state does not allow it", async () => {
    api.listCaseIcsaras.mockResolvedValue([ICSARA]);
    show({ ...IN_REVIEW, history: AWAITING.history });

    expect(
      await screen.findByText("El estado actual del caso no permite presentar la Adenda.")
    ).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("PDF de la Adenda"), { target: { files: [pdf()] } });
    expect(fileButton()).toBeDisabled();
  });

  it("picks the round by the ICSARAs issued in this case, not the newest the project has", async () => {
    const rounds = [bigIcsara(8, 2), ICSARA];
    api.listCaseIcsaras.mockResolvedValue(rounds);
    const first = show();
    expect(await screen.findByText("ICSARA N° 1")).toBeInTheDocument();
    expect(screen.getByText("Respondiste 0 de 2")).toBeInTheDocument();
    first.unmount();

    show(SECOND_ROUND);
    expect(await screen.findByText("ICSARA N° 2")).toBeInTheDocument();
    expect(screen.getByText("Respondiste 0 de 346")).toBeInTheDocument();
  });

  it("answers the newest issued round that has observations, not an empty one", async () => {
    api.listCaseIcsaras.mockResolvedValue([
      { ...ICSARA, id: 8, sequence: 2, observations: [] },
      ICSARA,
    ]);
    show(SECOND_ROUND);

    expect(await screen.findByText("ICSARA N° 1")).toBeInTheDocument();
  });

  it("names an observation without text by number and chapter, and links the official text (gap A)", async () => {
    api.listCaseIcsaras.mockResolvedValue([ICSARA]);
    renderWithQuery(<IcsaraWorkspace current={AWAITING} expedienteUrl={EXPEDIENTE} />);

    expect(await screen.findByText("Aclare el trazado.")).toBeInTheDocument();
    expect(screen.getByText("Observación N° 1 · Capítulo 2")).toBeInTheDocument();
    expect(
      screen.getByRole("link", { name: "Texto oficial: ver el ICSARA en el expediente" })
    ).toHaveAttribute("href", EXPEDIENTE);
    expect(screen.queryByText(/R1-C1-001/)).not.toBeInTheDocument();
  });

  it("names the chapter's title when it has one, and says where the text is without a link", async () => {
    api.listCaseIcsaras.mockResolvedValue([
      { ...ICSARA, observations: [{ ...ICSARA.observations[0]!, text: null }] },
    ]);
    show();

    expect(
      await screen.findByText("Observación N° 1 · Capítulo 1 · Descripción del proyecto")
    ).toBeInTheDocument();
    expect(screen.getByText("Texto oficial: ver el ICSARA en el expediente")).toBeInTheDocument();
    expect(screen.queryByRole("link")).not.toBeInTheDocument();
  });

  it("keeps the Adenda's filing when the ICSARA's observations are not loaded (gap B)", async () => {
    api.listCaseIcsaras.mockResolvedValue([{ ...ICSARA, observations: [] }]);
    show();

    expect(
      await screen.findByText("El SEA emitió el ICSARA; sus observaciones no están cargadas.")
    ).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "Presentar la Adenda" })).toBeInTheDocument();
    expect(screen.queryByText("Ninguna observación coincide")).not.toBeInTheDocument();
  });

  it("is read only on the real expediente", async () => {
    api.listCaseIcsaras.mockResolvedValue([ICSARA]);
    show(REPLAY);

    expect(await screen.findByText("Aclare el trazado.")).toBeInTheDocument();
    expect(answerBoxes()).toHaveLength(2);
    for (const box of answerBoxes()) expect(box).toHaveAttribute("readonly");
    expect(screen.queryByRole("button", { name: "Presentar la Adenda" })).not.toBeInTheDocument();
  });

  it("shows the procedure's reason and source when it refuses the step", async () => {
    api.listCaseIcsaras.mockResolvedValue([ICSARA]);
    api.uploadCaseDocument.mockResolvedValue(UPLOADED);
    api.applyCaseEvent.mockResolvedValue({
      ok: false,
      rejected: { reason: "solo el titular puede presentarla", legal_source: "RSEIA art. 38" },
    });
    show();
    await screen.findByText("ICSARA N° 1");
    fireEvent.change(screen.getByLabelText("PDF de la Adenda"), { target: { files: [pdf()] } });
    fireEvent.click(fileButton());

    expect(
      await screen.findByText(/El procedimiento no permite este paso: solo el titular/)
    ).toBeInTheDocument();
    expect(screen.getByText(/Fuente: RSEIA art. 38/)).toBeInTheDocument();
  });

  it("retries a failed filing with the same key, so it is never filed twice", async () => {
    api.listCaseIcsaras.mockResolvedValue([ICSARA]);
    api.uploadCaseDocument.mockResolvedValue(UPLOADED);
    api.applyCaseEvent.mockRejectedValueOnce(new Error("Could not apply file_adenda (HTTP 502)"));
    show();
    await screen.findByText("ICSARA N° 1");
    fireEvent.change(screen.getByLabelText("PDF de la Adenda"), { target: { files: [pdf()] } });

    fireEvent.click(fileButton());
    expect(await screen.findByText("No se pudo presentar la Adenda")).toBeInTheDocument();
    expect(screen.queryByText(/HTTP 502/)).not.toBeInTheDocument();

    api.newIdempotencyKey.mockReturnValue("key-2");
    api.applyCaseEvent.mockResolvedValue({ ok: true, case: IN_REVIEW });
    fireEvent.click(fileButton());
    expect(await screen.findByText("Adenda presentada")).toBeInTheDocument();
    const keys = api.applyCaseEvent.mock.calls.map(
      (call: unknown[]) => (call[1] as { idempotency_key: string }).idempotency_key
    );
    expect(keys).toEqual(["key-1", "key-1"]);
    expect(api.uploadCaseDocument).toHaveBeenCalledTimes(1);
  });

  it("shows a failed ICSARA load as an error, never as empty", async () => {
    api.listCaseIcsaras.mockRejectedValue(
      new Error("No se pudieron cargar las observaciones del ICSARA.")
    );
    show();
    expect(await screen.findByText("No se pudo cargar el ICSARA")).toBeInTheDocument();
    await waitFor(() => {
      expect(answerBoxes()).toHaveLength(0);
    });
  });

  it("keeps the Adenda's filing, with a retry, when the ICSARA fails to load", async () => {
    api.listCaseIcsaras.mockRejectedValue(new Error("HTTP 500"));
    show();
    expect(await screen.findByText("No se pudo cargar el ICSARA")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Reintentar" })).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "Presentar la Adenda" })).toBeInTheDocument();
  });

  it("keeps the Adenda reachable from Ahora te toca when the ICSARA fails to load", async () => {
    api.listCaseIcsaras.mockRejectedValue(new Error("HTTP 500"));
    renderWithQuery(<IcsaraSummary current={AWAITING} onAnswer={() => undefined} />);
    expect(await screen.findByText("No se pudo cargar el ICSARA")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Reintentar" })).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "Presentar la Adenda" })).toBeInTheDocument();
  });

  it("opens from the case page's ICSARA tab", async () => {
    api.getCase.mockResolvedValue(AWAITING);
    api.listCaseIcsaras.mockResolvedValue([ICSARA]);
    renderCase(vi.fn());

    fireEvent.click(await screen.findByRole("tab", { name: "Preguntas del SEA (ICSARA)" }));
    expect(await screen.findByText("ICSARA N° 1")).toBeInTheDocument();
    expect(screen.getByText("Respondiste 0 de 2")).toBeInTheDocument();
  });
});
