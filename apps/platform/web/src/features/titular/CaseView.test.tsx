import { fireEvent, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AWAITING, ICSARA, UPLOADED } from "./fixtures";
import { renderCase } from "./testRender";

const api = vi.hoisted(() => ({
  getCase: vi.fn(),
  getProject: vi.fn(),
  listCaseIcsaras: vi.fn(),
  listCaseDocuments: vi.fn(),
  uploadCaseDocument: vi.fn(),
  applyCaseEvent: vi.fn(),
  newIdempotencyKey: vi.fn(() => "key-1"),
  listIcsaraAnswers: vi.fn(),
  saveIcsaraAnswer: vi.fn(),
}));
vi.mock("@/api/client", () => api);
const participation = vi.hoisted(() => ({ getCaseParticipation: vi.fn() }));
vi.mock("@/api/participation", () => participation);

const EXPEDIENTE = "https://seia.sea.gob.cl/expediente/ficha/fichaPrincipal.php?id_expediente=1";

function open() {
  const onBack = vi.fn();
  renderCase(onBack);
  return onBack;
}

function pdf(name = "Adenda 1.pdf") {
  return new File(["%PDF-1.7"], name, { type: "application/pdf" });
}

describe("CaseView", () => {
  beforeEach(() => {
    for (const fn of Object.values(api)) fn.mockReset();
    api.newIdempotencyKey.mockReturnValue("key-1");
    participation.getCaseParticipation.mockResolvedValue({
      project_id: 5,
      expediente_name: "Línea Kimal – Lo Aguirre",
    });
    api.getProject.mockResolvedValue({
      expedientes: [{ name: "Línea Kimal – Lo Aguirre", url: EXPEDIENTE }],
    });
    api.listCaseIcsaras.mockResolvedValue([ICSARA]);
    api.listIcsaraAnswers.mockResolvedValue([]);
    window.localStorage.clear();
  });

  it("asks for the case as the titular and has the four tabs, landing on «Ahora te toca»", async () => {
    api.getCase.mockResolvedValue(AWAITING);
    open();

    const tabs = await screen.findAllByRole("tab");
    expect(tabs.map((t) => t.textContent)).toEqual([
      "Ahora te toca",
      "Preguntas del SEA (ICSARA)",
      "Historia",
      "Documentos",
    ]);
    expect(tabs[0]).toHaveAttribute("aria-selected", "true");
    expect(api.getCase).toHaveBeenCalledWith(42, "titular");
  });

  it("leads with the Adenda and sums up the ICSARA: loaded, answered and its deadline", async () => {
    api.getCase.mockResolvedValue(AWAITING);
    api.listIcsaraAnswers.mockResolvedValue([
      { observation_id: 101, text: "Listo.", updated_at: "2026-12-05T15:00:00Z" },
    ]);
    open();

    expect(await screen.findByText("2 observaciones cargadas · 1 respondidas")).toBeInTheDocument();
    expect(screen.getByText("Adenda vence el 15 de febrero de 2027")).toBeInTheDocument();
    expect(screen.getByText("Presentar la Adenda")).toBeInTheDocument();
    expect(screen.getByText("RSEIA art. 38")).toBeInTheDocument();
  });

  it("opens the ICSARA tab from «Ir a responder el ICSARA»", async () => {
    api.getCase.mockResolvedValue(AWAITING);
    open();

    fireEvent.click(await screen.findByRole("button", { name: "Ir a responder el ICSARA" }));
    expect(screen.getByRole("tab", { name: "Preguntas del SEA (ICSARA)" })).toHaveAttribute(
      "aria-selected",
      "true"
    );
    expect(await screen.findByText("ICSARA N° 1")).toBeInTheDocument();
  });

  it("keeps «Presentar la Adenda» reachable when no observation is loaded (gap B)", async () => {
    api.getCase.mockResolvedValue(AWAITING);
    api.listCaseIcsaras.mockResolvedValue([{ ...ICSARA, observations: [] }]);
    api.uploadCaseDocument.mockResolvedValue(UPLOADED);
    api.applyCaseEvent.mockResolvedValue({
      ok: true,
      case: { ...AWAITING, state: "adenda_review", enabled: [] },
    });
    open();

    expect(
      await screen.findByText("El SEA emitió el ICSARA; sus observaciones no están cargadas.")
    ).toBeInTheDocument();
    expect(
      screen.getByRole("link", { name: "Texto oficial: ver el ICSARA en el expediente" })
    ).toHaveAttribute("href", EXPEDIENTE);
    const bar = screen.getByRole("region", { name: "Presentar la Adenda" });
    fireEvent.change(within(bar).getByLabelText("PDF de la Adenda"), {
      target: { files: [pdf()] },
    });
    fireEvent.click(within(bar).getByRole("button", { name: "Presentar la Adenda" }));

    expect(await screen.findByText("Adenda presentada")).toBeInTheDocument();
    expect(api.applyCaseEvent).toHaveBeenCalledWith(42, {
      event: "file_adenda",
      actor: "titular",
      idempotency_key: "key-1",
    });
  });

  it("says when it is not the titular's turn", async () => {
    api.getCase.mockResolvedValue({ ...AWAITING, state: "adenda_review", enabled: [] });
    open();

    expect(
      await screen.findByText(
        "Ahora no te toca actuar. El caso espera al SEA. Te avisaremos cuando cambie."
      )
    ).toBeInTheDocument();
  });

  it("shows the history the wiring gives, or its own list of steps", async () => {
    api.getCase.mockResolvedValue(AWAITING);
    renderCase(vi.fn(), (c) => <p>Historia con {c.history.length} pasos</p>);

    fireEvent.click(await screen.findByRole("tab", { name: "Historia" }));
    expect(screen.getByText("Historia con 3 pasos")).toBeInTheDocument();
  });

  it("shows a case that failed to load as an error with a retry", async () => {
    api.getCase.mockRejectedValue(new Error("Este caso no existe."));
    open();

    expect(await screen.findByText("No se pudo cargar el caso")).toBeInTheDocument();
  });

  it("goes back to the list", async () => {
    api.getCase.mockResolvedValue(AWAITING);
    const onBack = open();

    fireEvent.click(await screen.findByRole("button", { name: "Mis proyectos" }));
    expect(onBack).toHaveBeenCalled();
  });
});

describe("the case's documents", () => {
  beforeEach(() => {
    for (const fn of Object.values(api)) fn.mockReset();
    participation.getCaseParticipation.mockRejectedValue(new Error("sin participación"));
    api.listCaseIcsaras.mockResolvedValue([]);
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
