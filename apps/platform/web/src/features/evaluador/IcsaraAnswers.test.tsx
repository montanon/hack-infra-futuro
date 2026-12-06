// The evaluador reads the titular's answers under each observation (HIF-213), once the Adenda
// answering that ICSARA was filed.
import { renderWithQuery } from "@hif/web/testing";
import { screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { Case, Icsara } from "./data";
import { IcsaraObservations } from "./IcsaraObservations";

const api = vi.hoisted(() => ({ listIcsaraAnswers: vi.fn() }));
vi.mock("@/api/client", () => api);

const step = (seq: number, event: string): Case["history"][number] => ({
  seq,
  kind: "step",
  event,
  actor: event === "file_adenda" ? "titular" : "sea",
  from_state: "admitted",
  to_state: "awaiting_adenda",
  legal_source: "Fuente de prueba",
  guards: [],
  inferred: false,
  kernel_sha256: "0".repeat(64),
  occurred_at: null,
  recorded_at: "2026-12-05T12:00:00Z",
});

/** Synthetic ICSARA with two observations. */
const ROUND: Icsara = {
  id: 11,
  sequence: 1,
  kind: "icsara",
  answer_due_on: null,
  observations: [
    { id: 1, obs_key: "R1-C1-001", chapter_no: "1", chapter_title: null, number: "1", text: "A" },
    { id: 2, obs_key: "R1-C1-002", chapter_no: "1", chapter_title: null, number: "2", text: "B" },
  ],
};

const FILED_ADENDA = [step(2, "issue_icsara"), step(3, "file_adenda")];

const show = (history: Case["history"]) =>
  renderWithQuery(<IcsaraObservations simulation history={history} icsaras={[ROUND]} caseId={4} />);

const observation = (n: number) =>
  screen.getByText(`Observación N° ${String(n)} · Capítulo 1`).closest("li") as HTMLElement;

beforeEach(() => {
  api.listIcsaraAnswers.mockReset();
});

describe("the titular's answers in the evaluador's Observaciones", () => {
  it("shows each answer with its date under its observation, and counts them", async () => {
    api.listIcsaraAnswers.mockResolvedValue([
      { observation_id: 1, text: "Se adjunta el trazado.", updated_at: "2026-12-05T15:00:00Z" },
    ]);
    show(FILED_ADENDA);

    expect(await screen.findByText("1 de 2 respondidas")).toBeInTheDocument();
    expect(api.listIcsaraAnswers).toHaveBeenCalledWith(4, 11);
    expect(within(observation(1)).getByText("Se adjunta el trazado.")).toBeInTheDocument();
    expect(within(observation(1)).getByText(/5 de diciembre de 2026/)).toHaveTextContent(
      "Respuesta del titular · 5 de diciembre de 2026"
    );
    expect(within(observation(2)).getByText("Sin respuesta aún")).toBeInTheDocument();
  });

  it("says no observation was answered when the Adenda brought none", async () => {
    api.listIcsaraAnswers.mockResolvedValue([]);
    show(FILED_ADENDA);

    expect(await screen.findByText("0 de 2 respondidas")).toBeInTheDocument();
    expect(screen.getAllByText("Sin respuesta aún")).toHaveLength(2);
  });

  it("shows no answer before the titular files the Adenda of that round", () => {
    // An Adenda filed before this ICSARA answers an earlier round, not this one.
    show([step(1, "file_adenda"), step(2, "issue_icsara")]);

    expect(
      screen.getByText("El titular aún no presenta la Adenda de esta ronda.")
    ).toBeInTheDocument();
    expect(screen.queryByText("Sin respuesta aún")).not.toBeInTheDocument();
    expect(api.listIcsaraAnswers).not.toHaveBeenCalled();
  });

  it("keeps the observations when the answers cannot be read", async () => {
    api.listIcsaraAnswers.mockRejectedValue(new Error("(HTTP 403)"));
    show(FILED_ADENDA);

    expect(
      await screen.findByText("No se pudieron cargar las respuestas del titular.")
    ).toBeInTheDocument();
    expect(screen.getByText("Observación N° 1 · Capítulo 1")).toBeInTheDocument();
    expect(screen.getByText("A")).toBeInTheDocument();
    expect(screen.queryByText(/HTTP 403/)).not.toBeInTheDocument();
  });
});
