import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import type { SimilaresQuery, SimilaresResult } from "@/api/client";
import { emptyReport, fullReport } from "@/test/similaresFixtures";

import { SimilaresConsulta } from "./SimilaresConsulta";

function fillForm(overrides: Record<string, string> = {}) {
  const values: Record<string, string> = {
    Latitud: "-33.44",
    Longitud: "-70.66",
    "Tipología (letra)": "x.1",
    ...overrides,
  };
  for (const [label, value] of Object.entries(values)) {
    fireEvent.change(screen.getByLabelText(label), { target: { value } });
  }
}

describe("SimilaresConsulta", () => {
  it("submits the parsed query and renders the report", async () => {
    const load = vi.fn<(q: SimilaresQuery) => Promise<SimilaresResult>>(() => Promise.resolve(fullReport()));
    render(<SimilaresConsulta load={load} />);
    fillForm({ "Comuna (opcional)": "Pudahuel", "Costo US$ (opcional)": "1000000" });
    fireEvent.click(screen.getByRole("button", { name: "Consultar" }));
    expect(load).toHaveBeenCalledWith({
      lon: -70.66,
      lat: -33.44,
      letraTipologia: "x.1",
      comuna: "Pudahuel",
      inversionUs: 1000000,
    });
    expect(await screen.findByText("Informe de proyectos similares")).toBeInTheDocument();
  });

  it("omits the optional fields when they are left empty", () => {
    const load = vi.fn<(q: SimilaresQuery) => Promise<SimilaresResult>>(() => Promise.resolve(fullReport()));
    render(<SimilaresConsulta load={load} />);
    fillForm();
    fireEvent.click(screen.getByRole("button", { name: "Consultar" }));
    expect(load).toHaveBeenCalledWith({ lon: -70.66, lat: -33.44, letraTipologia: "x.1" });
  });

  it("rejects non-numeric coordinates before calling the API", () => {
    const load = vi.fn<(q: SimilaresQuery) => Promise<SimilaresResult>>(() => Promise.resolve(fullReport()));
    render(<SimilaresConsulta load={load} />);
    fillForm({ Latitud: "abc" });
    fireEvent.click(screen.getByRole("button", { name: "Consultar" }));
    expect(load).not.toHaveBeenCalled();
    expect(screen.getByRole("alert")).toHaveTextContent("Latitud y longitud deben ser números");
  });

  it("requires a tipología", () => {
    const load = vi.fn<(q: SimilaresQuery) => Promise<SimilaresResult>>(() => Promise.resolve(fullReport()));
    render(<SimilaresConsulta load={load} />);
    fillForm({ "Tipología (letra)": "  " });
    fireEvent.click(screen.getByRole("button", { name: "Consultar" }));
    expect(load).not.toHaveBeenCalled();
    expect(screen.getByRole("alert")).toHaveTextContent("La tipología es obligatoria");
  });

  it("shows an API failure as an error, never as an empty report", async () => {
    const load = () => Promise.reject(new Error("No se pudo cargar el informe de proyectos similares"));
    render(<SimilaresConsulta load={load} />);
    fillForm();
    fireEvent.click(screen.getByRole("button", { name: "Consultar" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "No se pudo cargar el informe de proyectos similares"
    );
    expect(screen.queryByText("Informe de proyectos similares")).not.toBeInTheDocument();
  });

  it("renders an empty result as a report with coverage, not as an error", async () => {
    const load = () => Promise.resolve(emptyReport());
    render(<SimilaresConsulta load={load} />);
    fillForm();
    fireEvent.click(screen.getByRole("button", { name: "Consultar" }));
    expect(await screen.findByText("Informe de proyectos similares")).toBeInTheDocument();
    expect(screen.getByRole("complementary", { name: "Cobertura del resultado" })).toHaveTextContent(
      "no comparable project in the inventory"
    );
  });
});
