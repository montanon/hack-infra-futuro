import { ToastProvider } from "@hif/web/ui";
import { renderWithQuery } from "@hif/web/testing";
import { screen } from "@testing-library/react";
import { Suspense } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { VECINO_SCREENS } from "./vecino";

const api = vi.hoisted(() => ({
  listCases: vi.fn(() => Promise.resolve([])),
  getCase: vi.fn(),
  getProject: vi.fn(),
  isFollowingCase: vi.fn(() => Promise.resolve(false)),
  setFollowingCase: vi.fn(),
  listCaseDocuments: vi.fn(() => Promise.resolve([])),
  newIdempotencyKey: vi.fn(() => "key-1"),
}));
vi.mock("@/api/client", () => api);
vi.mock("@/api/participation", () => ({
  getCaseParticipation: vi.fn(() =>
    Promise.resolve({
      case_id: 5,
      project_id: 9,
      project_name: "Línea Sintética",
      expediente_name: null,
      windows: [],
    })
  ),
  submitObservation: vi.fn(),
}));

afterEach(() => {
  window.history.replaceState(null, "", "/");
});

describe("the vecino's case page in the app", () => {
  it("keeps the project's facts in Resumen and out of the rail, with the rail's source link", async () => {
    api.getCase.mockResolvedValue({
      id: 5,
      state: "admitted",
      mode: "simulation",
      version: 1,
      facts: [],
      kernel_sha256: "a".repeat(64),
      history: [],
      enabled: [],
    });
    api.getProject.mockResolvedValue({
      id: 9,
      name: "Línea Sintética",
      expedientes: [
        {
          seia_id: 1,
          name: "Línea Sintética",
          instrument: "EIA",
          listing_status: "En calificación",
          filed_on: "2025-01-02",
          url: "https://seia.sea.gob.cl/expediente/expediente.php?id_expediente=1",
          titular_name: "Titular Sintético S.A.",
          qualified_on: null,
          investment_usd: "10000000.00",
          typology_letter: "b.1",
          typology_name: "b.1) Líneas de transmisión eléctrica de alto voltaje",
          region_label: null,
          location_quality: "surveyed",
          lon: null,
          lat: null,
        },
      ],
      comunas: [{ cut: "13101", name: "SANTIAGO", region_code: 13 }],
      regions: [{ code: 13, name: "METROPOLITANA DE SANTIAGO" }],
    });
    window.history.replaceState(null, "", "/?screen=vecino&caso=5");
    const View = VECINO_SCREENS[0]?.view;
    if (View === undefined) throw new Error("no vecino screen");
    renderWithQuery(
      <ToastProvider>
        <Suspense fallback={null}>
          <View />
        </Suspense>
      </ToastProvider>
    );

    expect(await screen.findByRole("heading", { name: "Próximo plazo" })).toBeInTheDocument();
    expect(await screen.findByRole("heading", { name: "¿Qué es?" })).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "El proyecto" })).not.toBeInTheDocument();
  });
});
