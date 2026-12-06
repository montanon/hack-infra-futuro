import { renderWithQuery } from "@hif/web/testing";
import { fireEvent, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { CaseView } from "./CaseView";
import { AWAITING, IN_REVIEW, UPLOADED } from "./fixtures";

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
