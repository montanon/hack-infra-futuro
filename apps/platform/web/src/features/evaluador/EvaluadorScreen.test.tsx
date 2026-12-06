import { renderWithQuery } from "@hif/web/testing";
import { ToastProvider } from "@hif/web/ui";
import { fireEvent, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { Case } from "./data";
import { EvaluadorScreen, type EvaluadorSlots } from "./EvaluadorScreen";
import { FILED } from "./fixtures";

const api = vi.hoisted(() => ({
  getCase: vi.fn(),
  listCases: vi.fn(),
  applyCaseEvent: vi.fn(),
  newIdempotencyKey: vi.fn(() => "key-1"),
  listCaseIcsaras: vi.fn(),
  listCaseDocuments: vi.fn(),
  getProject: vi.fn(),
  isFollowingCase: vi.fn(),
  setFollowingCase: vi.fn(),
}));
vi.mock("@/api/client", () => api);

const participation = vi.hoisted(() => ({ getCaseParticipation: vi.fn() }));
vi.mock("@/api/participation", () => participation);

/** The case as the frame slot hands it to the role's content. */
let framed: Case = FILED;

/** Stand-ins for what app/ composes in: the workspace, the frame and the timeline. */
const slots: EvaluadorSlots = {
  workspace: ({ onOpen, actions }) => (
    <section aria-label="Espacio de casos">
      <button
        type="button"
        onClick={() => {
          onOpen(4);
        }}
      >
        Abrir fila 4
      </button>
      {actions}
    </section>
  ),
  caseFrame: ({ caseId, onBack, children }) => (
    <section aria-label={`Marco del caso ${String(caseId)}`}>
      <button type="button" onClick={onBack}>
        Casos
      </button>
      {children({ ...framed, id: caseId })}
    </section>
  ),
  timeline: ({ history, describe, actorLabel }) => (
    <ol aria-label="Historia">
      {history.map((row) => (
        <li key={row.seq}>
          {describe(row)} · {row.actor === null ? "" : actorLabel(row.actor)}
        </li>
      ))}
    </ol>
  ),
};

const renderScreen = () =>
  renderWithQuery(
    <ToastProvider>
      <EvaluadorScreen {...slots} />
    </ToastProvider>
  );

const tab = (name: string) => {
  fireEvent.click(screen.getByRole("tab", { name }));
};

describe("EvaluadorScreen", () => {
  beforeEach(() => {
    framed = FILED;
    api.getCase.mockReset().mockResolvedValue(FILED);
    api.listCaseIcsaras.mockReset().mockResolvedValue([]);
    api.listCaseDocuments.mockReset().mockResolvedValue([]);
    api.getProject.mockReset();
    participation.getCaseParticipation.mockReset().mockResolvedValue({
      case_id: 4,
      project_id: null,
      project_name: null,
      expediente_name: null,
      windows: [],
    });
    window.history.replaceState(null, "", "/?screen=evaluador");
  });

  afterEach(() => {
    window.history.replaceState(null, "", "/");
  });

  it("shows the case workspace with a small «Abrir por número» field", () => {
    renderScreen();

    expect(screen.getByRole("region", { name: "Espacio de casos" })).toBeInTheDocument();
    expect(screen.getByRole("form", { name: "Abrir un caso" })).toBeInTheDocument();
  });

  it("opens a row in the case page with its four tabs, «Ahora te toca» first, and puts it in the address", async () => {
    renderScreen();
    fireEvent.click(screen.getByRole("button", { name: "Abrir fila 4" }));

    expect(screen.getByRole("region", { name: "Marco del caso 4" })).toBeInTheDocument();
    expect(screen.getAllByRole("tab").map((t) => t.textContent)).toEqual([
      "Ahora te toca",
      "Observaciones",
      "Historia",
      "Documentos",
    ]);
    expect(screen.getByRole("tab", { name: "Ahora te toca" })).toHaveAttribute(
      "aria-selected",
      "true"
    );
    expect(await screen.findByRole("button", { name: "Admitir a trámite" })).toBeInTheDocument();
    expect(api.getCase).toHaveBeenCalledWith(4, "sea");
    expect(new URLSearchParams(window.location.search).get("caso")).toBe("4");
  });

  it("opens a case by its number, and goes back to the list from the frame", () => {
    renderScreen();
    fireEvent.change(screen.getByLabelText("Número de caso"), { target: { value: "9" } });
    fireEvent.click(screen.getByRole("button", { name: "Abrir" }));

    expect(screen.getByRole("region", { name: "Marco del caso 9" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Casos" }));
    expect(screen.getByRole("region", { name: "Espacio de casos" })).toBeInTheDocument();
    expect(new URLSearchParams(window.location.search).get("caso")).toBeNull();
  });

  it("opens the case a link names (?caso=) and follows the browser's back button", () => {
    window.history.replaceState(null, "", "/?screen=evaluador&caso=4");
    renderScreen();
    expect(screen.getByRole("region", { name: "Marco del caso 4" })).toBeInTheDocument();

    window.history.replaceState(null, "", "/?screen=evaluador");
    fireEvent(window, new PopStateEvent("popstate"));
    expect(screen.getByRole("region", { name: "Espacio de casos" })).toBeInTheDocument();
  });

  it("shows a real expediente as read-only, with no buttons to take a step", async () => {
    api.getCase.mockResolvedValue({ ...FILED, mode: "replay", enabled: [] });
    window.history.replaceState(null, "", "/?screen=evaluador&caso=4");
    renderScreen();

    expect(await screen.findByText("Expediente real: solo lectura")).toBeInTheDocument();
    const panel = screen.getByRole("tabpanel");
    expect(within(panel).queryByRole("button")).not.toBeInTheDocument();
  });

  it("shows the ICSARA observations and the citizen counts under «Observaciones»", async () => {
    framed = {
      ...FILED,
      history: [
        ...FILED.history,
        {
          ...FILED.history[0],
          seq: 2,
          event: "issue_icsara",
          actor: "sea",
        } as Case["history"][number],
      ],
    };
    api.listCaseIcsaras.mockResolvedValue([
      {
        id: 1,
        sequence: 1,
        kind: "icsara",
        answer_due_on: null,
        observations: [
          {
            id: 5,
            obs_key: "R1-C1-001",
            chapter_no: "3",
            chapter_title: null,
            number: "7",
            text: null,
          },
        ],
      },
    ]);
    participation.getCaseParticipation.mockResolvedValue({
      case_id: 4,
      project_id: null,
      project_name: null,
      expediente_name: null,
      windows: [
        {
          id: 1,
          kind: "pac",
          round: null,
          status: "open",
          opens_on: null,
          closes_on: null,
          closed_by_sea: false,
          observations: 2,
        },
      ],
    });
    window.history.replaceState(null, "", "/?screen=evaluador&caso=4");
    renderScreen();
    tab("Observaciones");

    expect(await screen.findAllByText("1 observación cargada")).not.toHaveLength(0);
    expect(screen.getByText("Observación N° 7 · Capítulo 3")).toBeInTheDocument();
    expect(await screen.findByText(/2 observaciones ciudadanas recibidas/)).toBeInTheDocument();
  });

  it("tells the history in the evaluador's words", () => {
    framed = {
      ...FILED,
      history: [
        ...FILED.history,
        {
          ...FILED.history[0],
          seq: 2,
          kind: "rejection",
          event: "admit",
          actor: "sea",
        } as Case["history"][number],
      ],
    };
    window.history.replaceState(null, "", "/?screen=evaluador&caso=4");
    renderScreen();
    tab("Historia");

    const history = screen.getByRole("list", { name: "Historia" });
    expect(within(history).getByText(/Rechazado: Admitir a trámite/)).toBeInTheDocument();
  });

  it("lists the case's documents, or says there are none", async () => {
    window.history.replaceState(null, "", "/?screen=evaluador&caso=4");
    renderScreen();
    tab("Documentos");

    expect(
      await screen.findByText("Este caso aún no tiene documentos subidos")
    ).toBeInTheDocument();
  });
});
