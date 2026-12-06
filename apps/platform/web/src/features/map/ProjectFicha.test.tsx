import { act, fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { renderWithQuery } from "@hif/web/testing";

import type { ExpedienteFicha } from "@/api/client";
import { fullReport } from "@/test/similaresFixtures";

import { expedienteFichaQuery } from "./data";
import { ProjectFicha } from "./ProjectFicha";

const { getExpediente, retryExpedienteFetch } = vi.hoisted(() => ({
  getExpediente: vi.fn(),
  retryExpedienteFetch: vi.fn(),
}));
// The data edge reads the typed client; the HTTP boundary is what these tests stub.
vi.mock("@/api/client", () => ({ getExpediente, retryExpedienteFetch }));

type Listing = ExpedienteFicha["expediente"];

function listing(overrides: Partial<Listing> = {}): Listing {
  return {
    seia_id: 999,
    name: "Parque Terra Energía Renovable",
    instrument: "EIA",
    listing_status: "En Calificación",
    filed_on: "2020-08-12",
    url: null,
    titular_name: "INNA Soluciones Renovables SpA.",
    qualified_on: null,
    investment_usd: "123000000",
    typology_letter: "i.4",
    typology_name: "Generación de energía",
    region_label: "II",
    location_quality: "surveyed",
    lon: -70.6,
    lat: -33.4,
    ...overrides,
  };
}

function inventoryOnly(overrides: Partial<Listing> = {}): ExpedienteFicha {
  return { expediente: listing(overrides), pack: null, records: [], fetch: null };
}

function mined(): ExpedienteFicha {
  const pack = fullReport().similars[0]?.expediente;
  if (pack === null || pack === undefined) throw new Error("fixture must carry a pack");
  return {
    expediente: listing({ listing_status: "Aprobado", qualified_on: "2024-12-20" }),
    pack,
    records: [],
    fetch: null,
  };
}

function renderFicha({ canRetryFetch = false }: { canRetryFetch?: boolean } = {}) {
  return renderWithQuery(
    <ProjectFicha seiaId={999} onClose={() => undefined} canRetryFetch={canRetryFetch} />
  );
}

describe("ProjectFicha", () => {
  it("offers «Ver el proyecto» when the app says where to open it, and opens that expediente", async () => {
    getExpediente.mockResolvedValue(inventoryOnly());
    const open = vi.fn(() => Promise.resolve(true));
    renderWithQuery(
      <ProjectFicha
        seiaId={999}
        onClose={() => undefined}
        onOpenProject={open}
        canRetryFetch={false}
      />
    );

    fireEvent.click(await screen.findByRole("button", { name: "Ver el proyecto" }));
    expect(open).toHaveBeenCalledWith(999);
  });

  it("shows no «Ver el proyecto» without a place to open it", async () => {
    getExpediente.mockResolvedValue(inventoryOnly());
    renderFicha();

    expect(await screen.findByRole("heading", { level: 3 })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Ver el proyecto" })).toBeNull();
  });

  it("shows a loading state while the ficha loads, never a fake empty one", () => {
    getExpediente.mockImplementation(() => new Promise<ExpedienteFicha>(() => undefined));
    renderFicha();

    expect(screen.getByRole("status")).toBeInTheDocument();
  });

  it("shows an honest error when the expediente is not in the platform", async () => {
    getExpediente.mockImplementation(() =>
      Promise.reject(new Error("Este expediente no está cargado en la plataforma."))
    );
    renderFicha();

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Este expediente no está cargado en la plataforma."
    );
  });

  it("shows the project data: nombre, titular, tipología, región, inversión, estado", async () => {
    getExpediente.mockImplementation(() => Promise.resolve(inventoryOnly()));
    renderFicha();

    expect(await screen.findByRole("heading", { name: "Parque Terra Energía Renovable" }));
    const ficha = screen.getByRole("region", { name: "Ficha del proyecto" });
    expect(ficha).toHaveTextContent("INNA Soluciones Renovables SpA.");
    expect(ficha).toHaveTextContent("i.4 — Generación de energía");
    expect(ficha).toHaveTextContent("II");
    expect(ficha).toHaveTextContent("US$ 123.000.000");
    expect(ficha).toHaveTextContent("En Calificación");
  });

  it("shows sin dato for missing data, never 1900", async () => {
    getExpediente.mockImplementation(() =>
      Promise.resolve(
        inventoryOnly({
          titular_name: null,
          typology_letter: null,
          typology_name: null,
          region_label: null,
          investment_usd: null,
          filed_on: null,
        })
      )
    );
    renderFicha();

    // The region is there from the start; its content arrives when the heading does.
    await screen.findByRole("heading", { name: "Parque Terra Energía Renovable" });
    const ficha = screen.getByRole("region", { name: "Ficha del proyecto" });
    expect(ficha).toHaveTextContent("sin dato");
    expect(ficha).not.toHaveTextContent("1900");
    expect(ficha).not.toHaveTextContent("US$");
  });

  it("an inventory-only expediente shows its two dates and a clear empty state, nothing invented", async () => {
    getExpediente.mockImplementation(() => Promise.resolve(inventoryOnly()));
    renderFicha();

    await screen.findByRole("heading", { name: "Parque Terra Energía Renovable" });
    const ficha = screen.getByRole("region", { name: "Ficha del proyecto" });
    // Presentación known, calificación open: en curso, never a guessed date.
    expect(ficha).toHaveTextContent("2020-08-12");
    expect(ficha).toHaveTextContent("en curso");
    expect(ficha).not.toHaveTextContent("ICSARA");
  });

  it("without a pack, the database records render as the timeline with document links (HIF-227)", async () => {
    getExpediente.mockImplementation(() =>
      Promise.resolve({
        ...inventoryOnly(),
        records: [
          {
            date: "2024-01-05",
            kind: "Resolución",
            title: "Res. Ex. 12",
            url: "https://seia.test/doc/1",
          },
          { date: null, kind: "recurso", title: "R-1", url: null },
        ],
      })
    );
    renderFicha();

    expect(await screen.findByText("Res. Ex. 12")).toBeInTheDocument();
    expect(
      screen.getByRole("region", { name: "Línea de tiempo del expediente" })
    ).toHaveTextContent(/5 ene 2024 · Resolución/);
    expect(screen.getByText("1 documento sin fecha")).toBeInTheDocument();
    expect(screen.getAllByRole("link", { name: "Ver documento" })).toHaveLength(1);
    expect(screen.getByRole("link", { name: "Ver documento" })).toHaveAttribute(
      "href",
      "https://seia.test/doc/1"
    );
    expect(screen.queryByText(/Aún no tenemos las actuaciones/)).toBeNull();
  });

  it("with a pack, the pack timeline stays and records are not shown (HIF-227)", async () => {
    getExpediente.mockImplementation(() =>
      Promise.resolve({
        ...mined(),
        records: [{ date: "2024-01-05", kind: "Resolución", title: "Res. Ex. 12", url: null }],
      })
    );
    renderFicha();

    expect(await screen.findByRole("region", { name: "Ficha del proyecto" })).toBeInTheDocument();
    expect(screen.queryByText("Res. Ex. 12")).toBeNull();
  });

  it("an expediente without a pack says plainly we lack its actuaciones, never the red error (HIF-183)", async () => {
    getExpediente.mockImplementation(() => Promise.resolve(inventoryOnly()));
    renderFicha();

    expect(
      await screen.findByText("Aún no tenemos las actuaciones de este expediente")
    ).toBeInTheDocument();
    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.queryByText(/No se pudo cargar/)).toBeNull();
    // Its inventory data is still there.
    expect(screen.getByRole("region", { name: "Ficha del proyecto" })).toHaveTextContent(
      "INNA Soluciones Renovables SpA."
    );
  });

  it("a mined expediente shows no empty state over its timeline (HIF-183)", async () => {
    getExpediente.mockImplementation(() => Promise.resolve(mined()));
    renderFicha();

    await screen.findByRole("list", { name: "Línea de tiempo del proyecto" });
    expect(screen.queryByText(/Aún no tenemos las actuaciones/)).toBeNull();
  });

  it("a network failure reads differently from a missing expediente (HIF-183)", async () => {
    getExpediente.mockImplementation(() =>
      Promise.reject(new Error("No pudimos conectar con la plataforma. Revisa tu conexión."))
    );
    renderFicha();

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("No pudimos conectar con la plataforma");
    expect(alert).not.toHaveTextContent("no está cargado");
    expect(screen.getByRole("button", { name: "Reintentar" })).toBeInTheDocument();
  });

  it("a mined expediente shows its real timeline: repeated etapas apart, with rounds and days", async () => {
    getExpediente.mockImplementation(() => Promise.resolve(mined()));
    renderFicha();

    const list = await screen.findByRole("list", { name: "Línea de tiempo del proyecto" });
    const items = list.querySelectorAll("li");
    // presentación, admisión, icsara 1, icsara 2, rca — five entries, ICSARA twice.
    expect(items).toHaveLength(5);
    const icsaras = [...items].filter((item) => item.textContent.includes("ICSARA"));
    expect(icsaras).toHaveLength(2);
    expect(icsaras[0]).toHaveTextContent("ronda 1");
    expect(icsaras[0]).toHaveTextContent("2024-05-24");
    expect(icsaras[1]).toHaveTextContent("ronda 2");
    // The RCA closes on its own day: the fixture's real date, no invention.
    expect(items[items.length - 1]).toHaveTextContent("RCA");
    expect(items[items.length - 1]).toHaveTextContent("2024-12-20");
  });

  it("lists the expediente's observations with their round, theme and agency", async () => {
    getExpediente.mockImplementation(() => Promise.resolve(mined()));
    renderFicha();

    const observations = await screen.findByRole("list", { name: "Observaciones del expediente" });
    expect(observations).toHaveTextContent("Síntesis sintética del problema");
    expect(observations).toHaveTextContent("ronda 1");
    expect(observations).toHaveTextContent("DGA");
  });

  it("an inventory-only expediente lists no observations and says why", async () => {
    getExpediente.mockImplementation(() => Promise.resolve(inventoryOnly()));
    renderFicha();

    expect(await screen.findByText(/sin observaciones cargadas/i)).toBeInTheDocument();
    expect(screen.queryByRole("list", { name: "Observaciones del expediente" })).toBeNull();
  });

  it("closes when its close button is pressed", async () => {
    const onClose = vi.fn();
    getExpediente.mockImplementation(() => Promise.resolve(inventoryOnly()));
    renderWithQuery(<ProjectFicha seiaId={999} onClose={onClose} canRetryFetch={false} />);

    await screen.findByRole("heading", { name: "Parque Terra Energía Renovable" });
    screen.getByRole("button", { name: "Cerrar" }).click();
    expect(onClose).toHaveBeenCalledOnce();
  });

  describe("on-demand fetch (HIF-228)", () => {
    type Fetch = NonNullable<ExpedienteFicha["fetch"]>;
    const withFetch = (fetch: Partial<Fetch>, records: ExpedienteFicha["records"] = []) => ({
      ...inventoryOnly(),
      records,
      fetch: { status: "running", documents_total: null, documents_done: 0, error: null, ...fetch },
    });

    it("pending shows the waiting text and no empty state", async () => {
      getExpediente.mockResolvedValue(withFetch({ status: "pending" }));
      renderFicha();
      expect(await screen.findByText("Trayendo el expediente desde el e-SEIA…")).toBeVisible();
      expect(screen.queryByText(/Aún no tenemos las actuaciones/)).toBeNull();
    });

    it("running shows the count, a progressbar and the records already saved", async () => {
      const record = { date: "2024-01-02", kind: "Adenda", title: "Adenda 1", url: null };
      getExpediente.mockResolvedValue(
        withFetch({ status: "running", documents_total: 48, documents_done: 12 }, [record])
      );
      renderFicha();
      expect(await screen.findByText("Descargando expediente: 12 de 48 documentos")).toBeVisible();
      const bar = screen.getByRole("progressbar");
      expect(bar).toHaveAttribute("aria-valuenow", "12");
      expect(bar).toHaveAttribute("aria-valuemax", "48");
      expect(screen.getByText("Adenda 1")).toBeVisible();
    });

    it("done hides the progress", async () => {
      getExpediente.mockResolvedValue(withFetch({ status: "done" }));
      renderFicha();
      await screen.findByRole("heading", { name: "Parque Terra Energía Renovable" });
      expect(screen.queryByRole("progressbar")).toBeNull();
      expect(screen.queryByText(/Trayendo el expediente/)).toBeNull();
    });

    it.each([
      ["failed", "No pudimos traer el expediente desde el e-SEIA en este momento."],
      ["blocked", "El e-SEIA pidió una verificación; lo intentaremos más tarde."],
    ] as const)("%s shows its text and Reintentar retries then refetches", async (status, text) => {
      getExpediente.mockClear();
      retryExpedienteFetch.mockResolvedValue({});
      getExpediente.mockResolvedValue(withFetch({ status, error: "boom" }));
      renderFicha({ canRetryFetch: true });
      expect(await screen.findByText(text)).toBeVisible();
      screen.getByRole("button", { name: "Reintentar" }).click();
      await waitFor(() => {
        expect(retryExpedienteFetch).toHaveBeenCalledWith(999);
      });
      await waitFor(() => {
        expect(getExpediente.mock.calls.length).toBeGreaterThan(1);
      });
    });

    it("a visitor who is not signed in sees no Reintentar, and is told to sign in", async () => {
      getExpediente.mockResolvedValue(withFetch({ status: "failed", error: "boom" }));
      renderFicha();
      expect(
        await screen.findByText("No pudimos traer el expediente desde el e-SEIA en este momento.")
      ).toBeVisible();
      expect(screen.queryByRole("button", { name: "Reintentar" })).toBeNull();
      expect(screen.getByText("Inicia sesión para pedirlo de nuevo.")).toBeVisible();
    });

    it("polls while pending or running and stops otherwise", () => {
      const options = expedienteFichaQuery(999);
      const interval = (status: Fetch["status"]) => {
        const refetchInterval = options.refetchInterval;
        if (typeof refetchInterval !== "function") throw new Error("interval must be a function");
        const data = withFetch({ status });
        return (refetchInterval as (q: unknown) => unknown)({ state: { data } });
      };
      expect(interval("pending")).toBe(2000);
      expect(interval("running")).toBe(2000);
      expect(interval("done")).toBe(false);
      expect(interval("failed")).toBe(false);
      expect(interval("blocked")).toBe(false);
    });

    describe("a fetch that never finishes (HIF-253)", () => {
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
  });
});
