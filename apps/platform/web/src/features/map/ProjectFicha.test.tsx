import { fireEvent, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { renderWithQuery } from "@hif/web/testing";

import type { ExpedienteFicha } from "@/api/client";
import { fullReport } from "@/test/similaresFixtures";

import { ProjectFicha } from "./ProjectFicha";

const { getExpediente } = vi.hoisted(() => ({ getExpediente: vi.fn() }));
// The data edge reads the typed client; the HTTP boundary is what these tests stub.
vi.mock("@/api/client", () => ({ getExpediente }));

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
  return { expediente: listing(overrides), pack: null };
}

function mined(): ExpedienteFicha {
  const pack = fullReport().similars[0]?.expediente;
  if (pack === null || pack === undefined) throw new Error("fixture must carry a pack");
  return {
    expediente: listing({ listing_status: "Aprobado", qualified_on: "2024-12-20" }),
    pack,
  };
}

function renderFicha() {
  return renderWithQuery(<ProjectFicha seiaId={999} onClose={() => undefined} />);
}

describe("ProjectFicha", () => {
  it("offers «Ver el proyecto» when the app says where to open it, and opens that expediente", async () => {
    getExpediente.mockResolvedValue(inventoryOnly());
    const open = vi.fn(() => Promise.resolve(true));
    renderWithQuery(<ProjectFicha seiaId={999} onClose={() => undefined} onOpenProject={open} />);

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
    renderWithQuery(<ProjectFicha seiaId={999} onClose={onClose} />);

    await screen.findByRole("heading", { name: "Parque Terra Energía Renovable" });
    screen.getByRole("button", { name: "Cerrar" }).click();
    expect(onClose).toHaveBeenCalledOnce();
  });
});
