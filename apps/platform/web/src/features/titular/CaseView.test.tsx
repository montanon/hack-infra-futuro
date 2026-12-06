import { renderWithQuery } from "@hif/web/testing";
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { CaseView } from "./CaseView";
import { AWAITING, ICSARA, IN_REVIEW, UPLOADED } from "./fixtures";

const api = vi.hoisted(() => ({
  getCase: vi.fn(),
  listCaseIcsaras: vi.fn(),
  listCaseDocuments: vi.fn(),
  uploadCaseDocument: vi.fn(),
  applyCaseEvent: vi.fn(),
  newIdempotencyKey: vi.fn(() => "key-1"),
}));
vi.mock("@/api/client", () => api);

function open() {
  const onBack = vi.fn();
  renderWithQuery(<CaseView caseId={42} title="Línea Kimal – Lo Aguirre" onBack={onBack} />);
  return onBack;
}

function pdf(name = "Adenda 1.pdf") {
  return new File(["%PDF-1.7"], name, { type: "application/pdf" });
}

describe("CaseView", () => {
  beforeEach(() => {
    for (const fn of Object.values(api)) fn.mockReset();
    api.newIdempotencyKey.mockReturnValue("key-1");
    window.localStorage.clear();
  });

  it("asks for the case as the titular and shows its state, moves with their article, and history", async () => {
    api.getCase.mockResolvedValue(AWAITING);
    open();

    expect(
      await screen.findByText("ICSARA emitido: debes presentar la Adenda")
    ).toBeInTheDocument();
    expect(api.getCase).toHaveBeenCalledWith(42, "titular");
    expect(screen.getByText("Simulación")).toBeInTheDocument();
    const moves = screen.getByRole("list", { name: "Lo que puedes hacer ahora" });
    expect(within(moves).getByText("Presentar la Adenda")).toBeInTheDocument();
    expect(within(moves).getByText("RSEIA art. 38")).toBeInTheDocument();
    expect(within(moves).getByText("Ley 19.880 art. 42")).toBeInTheDocument();
    const history = screen.getByRole("list", { name: "Historia del caso" });
    const steps = within(history).getAllByRole("listitem");
    expect(steps).toHaveLength(3);
    expect(steps[0]).toHaveTextContent("El caso se toma desde su ingreso al SEIA.");
    expect(steps[1]).toHaveTextContent("Admitir a trámite · SEA → Admitido a evaluación");
    expect(steps[2]).toHaveTextContent("RSEIA arts. 38, 50");
    // The step's legal date, not when the platform recorded it.
    expect(steps[2]).toHaveTextContent("20 nov 2026");
  });

  it("names every move and what it still waits on in Spanish, never the kernel's words", async () => {
    api.getCase.mockResolvedValue({
      ...AWAITING,
      enabled: [
        {
          event: "publish_radio_notices",
          to_state: "admitted",
          legal_source: "RSEIA art. 88",
          missing_guards: ["decision_period_lapsed"],
          inferred: false,
        },
      ],
    });
    open();

    const moves = await screen.findByRole("list", { name: "Más adelante" });
    expect(within(moves).getByText("Publicar avisos radiales")).toBeInTheDocument();
    expect(
      within(moves).getByText("Antes falta: que venza el plazo para decidir")
    ).toBeInTheDocument();
    expect(moves).not.toHaveTextContent(/Publish|_/);
  });

  it("lists the moves the titular can take now first, and folds the later ones away", async () => {
    const later = (event: "file_reposicion" | "sue_in_tribunal", guard: string) => ({
      event,
      to_state: "reposicion_pending" as const,
      legal_source: "Ley 19.300 art. 20",
      missing_guards: [guard],
      inferred: false,
    });
    api.getCase.mockResolvedValue({
      ...AWAITING,
      enabled: [
        later("file_reposicion", "within_reclamacion_period"),
        AWAITING.enabled[0]!,
        later("sue_in_tribunal", "within_court_period"),
      ],
    });
    open();

    const now = await screen.findByRole("list", { name: "Lo que puedes hacer ahora" });
    expect(within(now).getAllByRole("listitem")).toHaveLength(1);
    expect(within(now).getByText("Presentar la Adenda")).toBeInTheDocument();
    expect(now).not.toHaveTextContent("Antes falta");
    const disclosure = screen.getByText("Más adelante (2)").closest("details");
    expect(disclosure).not.toHaveAttribute("open");
    const folded = within(disclosure!).getByRole("list", { name: "Más adelante" });
    expect(within(folded).getByText("Presentar recurso de reposición")).toBeInTheDocument();
    expect(within(folded).getByText("Reclamar ante el Tribunal Ambiental")).toBeInTheDocument();
  });

  it("says it is not the titular's turn when every move still waits on something", async () => {
    api.getCase.mockResolvedValue({
      ...AWAITING,
      enabled: [{ ...AWAITING.enabled[0]!, missing_guards: ["adenda_deadline_lapsed"] }],
    });
    open();

    expect(await screen.findByText("Ahora no te toca actuar")).toBeInTheDocument();
    expect(screen.getByText("Más adelante (1)")).toBeInTheDocument();
  });

  it("says when it is not the titular's turn instead of an empty list", async () => {
    api.getCase.mockResolvedValue(IN_REVIEW);
    open();

    expect(await screen.findByText("Ahora no te toca actuar")).toBeInTheDocument();
  });

  it("shows a case that failed to load as an error with a retry", async () => {
    api.getCase.mockRejectedValue(new Error("Could not load case 42"));
    open();

    expect(await screen.findByText("No se pudo cargar el caso")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Reintentar" })).toBeInTheDocument();
  });

  it("goes back to the list", async () => {
    api.getCase.mockResolvedValue(AWAITING);
    const onBack = open();

    fireEvent.click(await screen.findByRole("button", { name: "← Mis proyectos" }));
    expect(onBack).toHaveBeenCalled();
  });
});

describe("taking a move (HIF-213)", () => {
  const WITHDRAW = {
    event: "withdraw" as const,
    to_state: "withdrawn" as const,
    legal_source: "Ley 19.880 art. 42",
    missing_guards: [],
    inferred: false,
  };

  beforeEach(() => {
    for (const fn of Object.values(api)) fn.mockReset();
    api.newIdempotencyKey.mockReturnValue("key-1");
    window.localStorage.clear();
  });

  it("takes a move the titular may take now through the kernel, as the titular", async () => {
    api.getCase.mockResolvedValue({ ...AWAITING, enabled: [AWAITING.enabled[0]!, WITHDRAW] });
    api.applyCaseEvent.mockResolvedValue({
      ok: true,
      case: { ...AWAITING, state: "withdrawn", enabled: [] },
    });
    open();

    fireEvent.click(await screen.findByRole("button", { name: "Desistir del proyecto" }));

    expect(await screen.findByText("Paso registrado: Desistido")).toBeInTheDocument();
    expect(api.applyCaseEvent).toHaveBeenCalledWith(42, {
      event: "withdraw",
      actor: "titular",
      idempotency_key: "key-1",
    });
  });

  it("shows the kernel's reason and legal source when it refuses a move", async () => {
    api.getCase.mockResolvedValue({ ...AWAITING, enabled: [WITHDRAW] });
    api.applyCaseEvent.mockResolvedValue({
      ok: false,
      rejected: {
        reason: "withdraw in state awaiting_adenda requires: x",
        legal_source: "Ley 19.880 art. 42",
      },
    });
    open();

    fireEvent.click(await screen.findByRole("button", { name: "Desistir del proyecto" }));

    expect(await screen.findByText("El procedimiento no permite este paso")).toBeInTheDocument();
    expect(screen.getByText("Fuente: Ley 19.880 art. 42")).toBeInTheDocument();
  });

  it("files the Adenda from its own tab, and offers no button for a move that still waits", async () => {
    api.getCase.mockResolvedValue({
      ...AWAITING,
      enabled: [
        AWAITING.enabled[0]!,
        {
          ...WITHDRAW,
          event: "file_reposicion" as const,
          missing_guards: ["within_reposicion_period"],
        },
      ],
    });
    open();

    const now = await screen.findByRole("list", { name: "Lo que puedes hacer ahora" });
    expect(
      within(now).queryByRole("button", { name: "Presentar la Adenda" })
    ).not.toBeInTheDocument();
    expect(
      within(now).getByText("Se presenta en «Responder ICSARA», con su PDF.")
    ).toBeInTheDocument();
    const later = screen.getByRole("list", { name: "Más adelante" });
    expect(within(later).queryByRole("button")).not.toBeInTheDocument();
  });
});

describe("answering the ICSARA", () => {
  beforeEach(() => {
    for (const fn of Object.values(api)) fn.mockReset();
    api.newIdempotencyKey.mockReturnValue("key-1");
    window.localStorage.clear();
  });

  async function openIcsara() {
    open();
    fireEvent.click(await screen.findByRole("tab", { name: "Responder ICSARA" }));
  }

  function answerAll() {
    fireEvent.change(screen.getByRole("textbox", { name: /Observación 1 · Capítulo 1\./ }), {
      target: { value: "Se adjunta el trazado." },
    });
    fireEvent.change(screen.getByRole("textbox", { name: /Capítulo 2 \(R1-C2-001\)/ }), {
      target: { value: "Se corrige." },
    });
  }

  it("lists each observation with its official text, counts answers and keeps them as a draft", async () => {
    api.getCase.mockResolvedValue(AWAITING);
    api.listCaseIcsaras.mockResolvedValue([ICSARA]);
    await openIcsara();

    expect(await screen.findByText("ICSARA N° 1")).toBeInTheDocument();
    expect(screen.getByText("Aclare el trazado.")).toBeInTheDocument();
    expect(screen.getByText(/Respondiste 0 de 2 observaciones/)).toBeInTheDocument();

    answerAll();

    expect(screen.getByText(/Respondiste 2 de 2 observaciones/)).toBeInTheDocument();
    expect(JSON.parse(window.localStorage.getItem("hif.titular.adenda.42.7") ?? "{}")).toEqual({
      "101": "Se adjunta el trazado.",
      "102": "Se corrige.",
    });
  });

  it("files the Adenda once the PDF is attached, warning about unanswered observations", async () => {
    api.getCase.mockResolvedValueOnce(AWAITING).mockResolvedValue(IN_REVIEW);
    api.listCaseIcsaras.mockResolvedValue([ICSARA]);
    api.uploadCaseDocument.mockResolvedValue({ ...UPLOADED, kind: "adenda" });
    api.applyCaseEvent.mockResolvedValue({ ok: true, case: IN_REVIEW });
    await openIcsara();
    await screen.findByText("ICSARA N° 1");

    const file = screen.getByRole("button", { name: "Presentar Adenda" });
    expect(file).toBeDisabled();
    expect(screen.getByText("Adjunta el PDF de la Adenda.")).toBeInTheDocument();
    const adenda = pdf();
    fireEvent.change(screen.getByLabelText("PDF de la Adenda"), { target: { files: [adenda] } });
    expect(file).toBeEnabled();
    expect(screen.getByText("Quedan 2 observaciones sin respuesta")).toBeInTheDocument();
    answerAll();
    expect(screen.queryByText(/sin respuesta/)).not.toBeInTheDocument();

    fireEvent.click(file);

    expect(await screen.findByText("Adenda presentada")).toBeInTheDocument();
    // The case moved on: once filed, no reason why it cannot be filed.
    await waitFor(() => {
      expect(api.getCase).toHaveBeenCalledTimes(2);
    });
    expect(screen.queryByText(/no permite presentar/)).not.toBeInTheDocument();
    expect(screen.queryByText("Adjunta el PDF de la Adenda.")).not.toBeInTheDocument();
    expect(api.uploadCaseDocument).toHaveBeenCalledWith(42, adenda, "Adenda 1.pdf", "adenda");
    expect(api.applyCaseEvent).toHaveBeenCalledWith(42, {
      event: "file_adenda",
      actor: "titular",
      idempotency_key: "key-1",
    });
    expect(window.localStorage.getItem("hif.titular.adenda.42.7")).toBeNull();
  });

  it("starts a fresh form when the SEA issues a new ICSARA after a filing", async () => {
    api.getCase.mockResolvedValue(AWAITING);
    api.listCaseIcsaras.mockResolvedValue([ICSARA]);
    api.uploadCaseDocument.mockResolvedValue({ ...UPLOADED, kind: "adenda" });
    api.applyCaseEvent.mockResolvedValue({ ok: true, case: AWAITING });
    const { client } = renderWithQuery(
      <CaseView caseId={42} title="Línea Kimal – Lo Aguirre" onBack={vi.fn()} />
    );
    fireEvent.click(await screen.findByRole("tab", { name: "Responder ICSARA" }));
    await screen.findByText("ICSARA N° 1");
    fireEvent.change(screen.getByLabelText("PDF de la Adenda"), { target: { files: [pdf()] } });
    fireEvent.click(screen.getByRole("button", { name: "Presentar Adenda" }));
    expect(await screen.findByText("Adenda presentada")).toBeInTheDocument();

    api.listCaseIcsaras.mockResolvedValue([{ ...ICSARA, id: 8, sequence: 2 }, ICSARA]);
    await client.invalidateQueries();

    expect(await screen.findByText("ICSARA N° 2")).toBeInTheDocument();
    expect(screen.queryByText("Adenda presentada")).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("PDF de la Adenda"), { target: { files: [pdf()] } });
    expect(screen.getByRole("button", { name: "Presentar Adenda" })).toBeEnabled();
  });

  it("shows the kernel's reason and legal source when it refuses the step", async () => {
    api.getCase.mockResolvedValue(AWAITING);
    api.listCaseIcsaras.mockResolvedValue([ICSARA]);
    api.uploadCaseDocument.mockResolvedValue(UPLOADED);
    api.applyCaseEvent.mockResolvedValue({
      ok: false,
      rejected: { reason: "only titular may file_adenda", legal_source: "RSEIA art. 38" },
    });
    await openIcsara();
    await screen.findByText("ICSARA N° 1");
    answerAll();
    fireEvent.change(screen.getByLabelText("PDF de la Adenda"), { target: { files: [pdf()] } });

    fireEvent.click(screen.getByRole("button", { name: "Presentar Adenda" }));

    expect(await screen.findByText("El procedimiento no permite este paso")).toBeInTheDocument();
    expect(screen.getByText("Fuente: RSEIA art. 38")).toBeInTheDocument();
  });

  it("retries a failed filing with the same key, so it is never filed twice", async () => {
    api.getCase.mockResolvedValue(AWAITING);
    api.listCaseIcsaras.mockResolvedValue([ICSARA]);
    api.uploadCaseDocument.mockResolvedValue(UPLOADED);
    api.applyCaseEvent.mockRejectedValueOnce(new Error("Could not apply file_adenda (HTTP 502)"));
    await openIcsara();
    await screen.findByText("ICSARA N° 1");
    answerAll();
    fireEvent.change(screen.getByLabelText("PDF de la Adenda"), { target: { files: [pdf()] } });

    fireEvent.click(screen.getByRole("button", { name: "Presentar Adenda" }));
    expect(await screen.findByText("No se pudo presentar la Adenda")).toBeInTheDocument();
    expect(screen.getByText(/no se pudo registrar el paso/)).toBeInTheDocument();
    expect(screen.queryByText(/HTTP 502/)).not.toBeInTheDocument();

    api.newIdempotencyKey.mockReturnValue("key-2");
    api.applyCaseEvent.mockResolvedValue({ ok: true, case: IN_REVIEW });
    fireEvent.click(screen.getByRole("button", { name: "Presentar Adenda" }));
    expect(await screen.findByText("Adenda presentada")).toBeInTheDocument();
    const keys = api.applyCaseEvent.mock.calls.map(
      (call: unknown[]) => (call[1] as { idempotency_key: string }).idempotency_key
    );
    expect(keys).toEqual(["key-1", "key-1"]);
    expect(api.uploadCaseDocument).toHaveBeenCalledTimes(1); // the stored PDF is not sent again
  });

  it("does not offer filing when the case's state does not allow it", async () => {
    api.getCase.mockResolvedValue(IN_REVIEW);
    api.listCaseIcsaras.mockResolvedValue([ICSARA]);
    await openIcsara();

    expect(
      await screen.findByText("El estado actual del caso no permite presentar una Adenda.")
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Presentar Adenda" })).toBeDisabled();
  });

  it("answers the newest round that has observations, not an empty newer one", async () => {
    api.getCase.mockResolvedValue(AWAITING);
    api.listCaseIcsaras.mockResolvedValue([
      { ...ICSARA, id: 8, sequence: 2, observations: [] },
      ICSARA,
    ]);
    await openIcsara();

    expect(await screen.findByText("ICSARA N° 1")).toBeInTheDocument();
    expect(screen.getByText(/Respondiste 0 de 2 observaciones/)).toBeInTheDocument();
  });

  it("says when the case has no ICSARA yet, and when it failed to load", async () => {
    api.getCase.mockResolvedValue(AWAITING);
    api.listCaseIcsaras.mockResolvedValue([]);
    await openIcsara();
    expect(await screen.findByText("Tu caso aún no tiene un ICSARA")).toBeInTheDocument();
  });

  it("shows a failed ICSARA load as an error, never as empty", async () => {
    api.getCase.mockResolvedValue(AWAITING);
    api.listCaseIcsaras.mockRejectedValue(
      new Error("No se pudieron cargar las observaciones del ICSARA.")
    );
    await openIcsara();
    expect(await screen.findByText("No se pudo cargar el ICSARA")).toBeInTheDocument();
  });
});

describe("the case's documents", () => {
  beforeEach(() => {
    for (const fn of Object.values(api)) fn.mockReset();
    window.localStorage.clear();
  });

  async function openDocuments() {
    open();
    fireEvent.click(await screen.findByRole("tab", { name: "Documentos" }));
  }

  it("lists uploads with name, kind, size and date, and uploads a new PDF", async () => {
    api.getCase.mockResolvedValue(AWAITING);
    api.listCaseDocuments.mockResolvedValueOnce([]).mockResolvedValue([UPLOADED]);
    api.uploadCaseDocument.mockResolvedValue(UPLOADED);
    await openDocuments();

    expect(
      await screen.findByText("Aún no has subido documentos a este caso.")
    ).toBeInTheDocument();
    const send = screen.getByRole("button", { name: "Subir documento" });
    expect(send).toBeDisabled();
    const file = pdf("Anexo 3.pdf");
    fireEvent.change(screen.getByLabelText("Subir un PDF al caso"), { target: { files: [file] } });
    fireEvent.click(send);

    expect(await screen.findByText("Documento subido")).toBeInTheDocument();
    expect(api.uploadCaseDocument).toHaveBeenCalledWith(42, file, "Anexo 3.pdf", "other");
    const table = await screen.findByRole("table", { name: "Documentos del caso" });
    expect(within(table).getByText("Anexo 3.pdf")).toBeInTheDocument();
    expect(within(table).getByText("2.4 MB")).toBeInTheDocument();
    expect(within(table).getByText("Leído · 12 págs.")).toBeInTheDocument();
  });

  it("says why an upload failed", async () => {
    api.getCase.mockResolvedValue(AWAITING);
    api.listCaseDocuments.mockResolvedValue([]);
    api.uploadCaseDocument.mockRejectedValue(new Error("El archivo no es un PDF."));
    await openDocuments();
    await screen.findByText("Aún no has subido documentos a este caso.");

    fireEvent.change(screen.getByLabelText("Subir un PDF al caso"), { target: { files: [pdf()] } });
    fireEvent.click(screen.getByRole("button", { name: "Subir documento" }));

    expect(await screen.findByText("No se pudo subir el documento")).toBeInTheDocument();
    expect(screen.getByText("El archivo no es un PDF.")).toBeInTheDocument();
  });

  it("shows a failed list as an error with a retry", async () => {
    api.getCase.mockResolvedValue(AWAITING);
    api.listCaseDocuments.mockRejectedValue(
      new Error("No se pudieron cargar los documentos del caso.")
    );
    await openDocuments();

    expect(await screen.findByText("No se pudieron cargar los documentos")).toBeInTheDocument();
  });
});
