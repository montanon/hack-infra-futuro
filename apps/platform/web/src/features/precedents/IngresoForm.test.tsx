import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import fixtureJson from "./fixture.json";
import { IngresoForm } from "./IngresoForm";
import { SUBMISSION_SLOT } from "./submission";
import type { PrecedentsFixture, ThemeId } from "./types";

const fixture = fixtureJson as PrecedentsFixture;
const chapterOf = (theme: ThemeId) => {
  const c = fixture.chapters.find((ch) => ch.id === theme);
  if (c === undefined) throw new Error(theme);
  return c;
};
const field = (theme: ThemeId) => {
  const c = chapterOf(theme);
  const box = screen.getByLabelText(`Cap. ${String(c.number)} · ${c.title}`).closest("li");
  if (box === null) throw new Error("no field");
  return box;
};
// A chapter of the real fixture where the agent found nothing for some topic.
const redTheme = fixture.findings.find(
  (f) => f.status === "no_encontrado" && fixture.dia_excerpts?.[f.theme] !== undefined
)?.theme;

describe("IngresoForm", () => {
  beforeEach(() => {
    localStorage.clear();
  });
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.useRealTimers();
  });

  it("loads the example, reviews it, and files once every not-found topic is answered", () => {
    vi.stubGlobal("matchMedia", (query: string) => ({ matches: query.includes("reduce") }));
    render(<IngresoForm fixture={fixture} />);
    fireEvent.click(screen.getByRole("button", { name: /Cargar la DIA de ejemplo/ }));
    fireEvent.change(screen.getByLabelText("Tipología"), { target: { value: "ñ.3" } });
    const presentar = screen.getByRole("button", { name: "Presentar al SEA" });
    expect(presentar).toBeDisabled();

    fireEvent.click(screen.getByRole("button", { name: "Revisar todo con el agente" }));
    if (redTheme === undefined) throw new Error("the fixture has no not-found topic");
    const red = within(field(redTheme));
    expect(
      red.getByText("El SEA pidió esto a un proyecto similar y no lo encontramos en este texto")
    ).toBeInTheDocument();
    expect(red.getAllByText("Observación del agente").length).toBeGreaterThan(0);
    expect(red.getAllByText(/^Lo que el SEA pidió a .* \(extracto\)$/).length).toBeGreaterThan(0);
    expect(presentar).toBeDisabled();

    const next = () => screen.queryAllByText("Lo corregí")[0]?.closest("button");
    for (let b = next(); b !== undefined && b !== null; b = next()) fireEvent.click(b);
    expect(within(field(redTheme)).getByText("Respondido")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Presentar al SEA" }));
    expect(screen.getByText("Ingreso enviado con tu autorrevisión adjunta.")).toBeInTheDocument();
    expect(screen.getByText("Simulación: no se presenta en e-SEIA.")).toBeInTheDocument();
    const stored = JSON.parse(localStorage.getItem(SUBMISSION_SLOT) ?? "{}") as {
      project: { tipologia: string };
      chapters: Record<string, string>;
    };
    expect(stored.project.tipologia).toBe("ñ.3");
    expect(stored.chapters[redTheme]).toBe("respondido");
  }, 20_000); // Answers every not-found note through the DOM: slow on a loaded machine.

  it("shows a spinner with real steps, and gives an edited text no recorded verdict", async () => {
    vi.useFakeTimers();
    render(<IngresoForm fixture={fixture} />);
    fireEvent.click(screen.getByRole("button", { name: /Cargar la DIA de ejemplo/ }));
    if (redTheme === undefined) throw new Error("the fixture has no not-found topic");
    const c = chapterOf(redTheme);
    const box = screen.getByLabelText(`Cap. ${String(c.number)} · ${c.title}`);
    fireEvent.change(box, { target: { value: "Mi propio texto del capítulo." } });
    fireEvent.blur(box);
    expect(within(field(redTheme)).getByText("Leyendo el capítulo…")).toBeInTheDocument();
    await act(async () => {
      await vi.advanceTimersByTimeAsync(2100);
    });
    expect(
      within(field(redTheme)).getByText(/Editaste el texto: la revisión grabada ya no aplica/)
    ).toBeInTheDocument();
  });

  it("asks a live review for an edited text when given one", async () => {
    vi.stubGlobal("matchMedia", (query: string) => ({ matches: query.includes("reduce") }));
    const liveReview = vi.fn(() => Promise.resolve({ findings: [], model: "modelo-x" }));
    render(<IngresoForm fixture={fixture} liveReview={liveReview} />);
    if (redTheme === undefined) throw new Error("the fixture has no not-found topic");
    const c = chapterOf(redTheme);
    const box = screen.getByLabelText(`Cap. ${String(c.number)} · ${c.title}`);
    fireEvent.change(box, { target: { value: "Otro texto." } });
    await act(async () => {
      fireEvent.blur(box);
      await Promise.resolve();
    });
    expect(liveReview).toHaveBeenCalledWith(redTheme, "Otro texto.");
    expect(
      await within(field(redTheme)).findByText(/Revisión en vivo · modelo-x/)
    ).toBeInTheDocument();
  });

  it("shows a failed live review's message with a retry", async () => {
    vi.stubGlobal("matchMedia", (query: string) => ({ matches: query.includes("reduce") }));
    const liveReview = vi.fn(() =>
      Promise.reject(new Error("El agente no está disponible ahora. Reintenta en un momento."))
    );
    render(<IngresoForm fixture={fixture} liveReview={liveReview} />);
    if (redTheme === undefined) throw new Error("the fixture has no not-found topic");
    const c = chapterOf(redTheme);
    const box = screen.getByLabelText(`Cap. ${String(c.number)} · ${c.title}`);
    fireEvent.change(box, { target: { value: "Otro texto." } });
    fireEvent.blur(box);
    const inField = within(field(redTheme));
    expect(await inField.findByText(/El agente no está disponible ahora/)).toBeInTheDocument();
    fireEvent.click(inField.getByRole("button", { name: "Reintentar" }));
    await inField.findByText(/El agente no está disponible ahora/);
    expect(liveReview).toHaveBeenCalledTimes(2);
  });
});
