import { beforeEach, describe, expect, it, vi } from "vitest";

import { workspaceSource } from "./data";

const api = vi.hoisted(() => ({
  listCases: vi.fn(),
  getCase: vi.fn(),
  newIdempotencyKey: vi.fn(),
}));
vi.mock("@/api/client", () => api);
vi.mock("@/api/participation", () => ({ getCaseParticipation: vi.fn() }));

const KIMAL = {
  id: 42,
  state: "awaiting_adenda",
  mode: "live",
  version: 9,
  project: { id: 5, name: "Línea Kimal – Lo Aguirre" },
  seia_id: 2147000000,
  last_step_at: "2026-11-20T13:00:00Z",
  imported: false,
};
type Row = typeof KIMAL & { forked?: boolean };

function serve(rows: Row[]) {
  api.listCases.mockImplementation(({ mode }: { mode?: string }) =>
    Promise.resolve(mode === undefined ? rows : rows.filter((r) => r.mode === mode))
  );
}

const ids = async () => (await workspaceSource.listCases({ limit: 100 })).map((c) => c.id);

describe("the titular's workspace source", () => {
  beforeEach(() => {
    api.listCases.mockReset();
  });

  it("asks for live and simulated cases by mode, as the titular, so imports cannot crowd them out", async () => {
    serve([KIMAL]);
    await ids();
    expect(api.listCases).toHaveBeenCalledWith({ actor: "titular", mode: "live", limit: 100 });
    expect(api.listCases).toHaveBeenCalledWith({
      actor: "titular",
      mode: "simulation",
      limit: 100,
    });
  });

  it("keeps the titular's own cases, not imported or replayed history", async () => {
    serve([
      { ...KIMAL, id: 1, mode: "replay" },
      { ...KIMAL, id: 2, imported: true },
      { ...KIMAL, id: 3, project: { id: 3, name: "Mi caso" } },
      { ...KIMAL, id: 4, mode: "simulation", project: { id: 4, name: "Simulado" } },
    ]);
    expect(await ids()).toEqual([3, 4]);
  });

  it("keeps only the current simulation of each project, and every fork when the API says so", async () => {
    serve([
      { ...KIMAL, id: 100, mode: "simulation", last_step_at: "2026-11-01T00:00:00Z" },
      { ...KIMAL, id: 200, mode: "simulation" },
      { ...KIMAL, id: 150, mode: "simulation", forked: true },
    ]);
    expect((await ids()).sort()).toEqual([150, 200]);
  });

  it("asks for a case's moves as the titular", async () => {
    api.getCase.mockResolvedValue({ id: 42 });
    await workspaceSource.getCase(42);
    expect(api.getCase).toHaveBeenCalledWith(42, "titular");
  });
});
