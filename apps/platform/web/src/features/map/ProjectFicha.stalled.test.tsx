import { act, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { renderWithQuery } from "@hif/web/testing";

import type { ExpedienteFicha } from "@/api/client";

import { expedienteFichaQuery } from "./data";
import { ProjectFicha } from "./ProjectFicha";

const { getExpediente, retryExpedienteFetch } = vi.hoisted(() => ({
  getExpediente: vi.fn(),
  retryExpedienteFetch: vi.fn(),
}));
// The data edge reads the typed client; the HTTP boundary is what these tests stub.
vi.mock("@/api/client", () => ({ getExpediente, retryExpedienteFetch }));

type Fetch = NonNullable<ExpedienteFicha["fetch"]>;

function withFetch(fetch: Partial<Fetch>): ExpedienteFicha {
  return {
    expediente: {
      seia_id: 999,
      name: "Parque Terra Energía Renovable",
      instrument: "EIA",
      listing_status: "En Calificación",
      filed_on: "2020-08-12",
      url: null,
      titular_name: null,
      qualified_on: null,
      investment_usd: null,
      typology_letter: null,
      typology_name: null,
      region_label: null,
      location_quality: "surveyed",
      lon: -70.6,
      lat: -33.4,
    },
    pack: null,
    records: [],
    fetch: { status: "running", documents_total: null, documents_done: 0, error: null, ...fetch },
  };
}

function renderFicha() {
  return renderWithQuery(
    <ProjectFicha seiaId={999} onClose={() => undefined} canRetryFetch={false} />
  );
}

describe("ProjectFicha: a fetch that never finishes (HIF-253)", () => {
  const STALLED_TEXT = "No pudimos traer el expediente desde el e-SEIA en este momento.";

  it.each(["stalled", "failed"] as const)(
    "%s stops polling and shows the inventory, not an empty timeline",
    async (status) => {
      getExpediente.mockResolvedValue(withFetch({ status }));
      renderFicha();
      expect(await screen.findByText(STALLED_TEXT)).toBeVisible();
      expect(screen.queryByText(/Trayendo el expediente/)).toBeNull();
      const refetchInterval = expedienteFichaQuery(999).refetchInterval;
      if (typeof refetchInterval !== "function") throw new Error("interval must be a function");
      const data = withFetch({ status });
      expect((refetchInterval as (q: unknown) => unknown)({ state: { data } })).toBe(false);
    }
  );

  async function advance(ms: number) {
    await act(() => vi.advanceTimersByTimeAsync(ms));
  }

  it("keeps polling a pending fetch: the API says when nobody takes the queue", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      getExpediente.mockClear();
      getExpediente.mockResolvedValue(withFetch({ status: "pending" }));
      renderFicha();
      expect(await screen.findByText("Trayendo el expediente desde el e-SEIA…")).toBeVisible();
      await advance(5 * 60_000);
      expect(screen.queryByText(STALLED_TEXT)).toBeNull();
      const calls = getExpediente.mock.calls.length;
      await advance(30_000);
      expect(getExpediente.mock.calls.length).toBeGreaterThan(calls);
    } finally {
      vi.useRealTimers();
    }
  });

  it("keeps polling a running fetch that makes progress", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      let done = 0;
      getExpediente.mockImplementation(() =>
        Promise.resolve(
          withFetch({ status: "running", documents_total: 500, documents_done: done++ })
        )
      );
      renderFicha();
      await advance(5 * 60_000);
      expect(screen.queryByText(STALLED_TEXT)).toBeNull();
    } finally {
      getExpediente.mockReset();
      vi.useRealTimers();
    }
  });

  it("gives up after about three minutes of a running fetch with no progress", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      getExpediente.mockClear();
      getExpediente.mockResolvedValue(
        withFetch({ status: "running", documents_total: 10, documents_done: 2 })
      );
      renderFicha();
      await advance(3 * 60_000 + 5_000);
      expect(await screen.findByText(STALLED_TEXT)).toBeVisible();
      const calls = getExpediente.mock.calls.length;
      await advance(30_000);
      expect(getExpediente.mock.calls.length).toBe(calls);
    } finally {
      vi.useRealTimers();
    }
  });
});
