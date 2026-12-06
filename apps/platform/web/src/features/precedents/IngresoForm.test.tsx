import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import fixtureJson from "./fixture.json";
import { IngresoForm } from "./IngresoForm";
import { OTHER_COMUNA, comparablesCaption } from "./ingresoDraft";
import { SUBMISSION_SLOT } from "./submission";
import type { Finding, PrecedentsFixture, ThemeId } from "./types";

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
const textareaOf = (theme: ThemeId) => {
  const box = field(theme).querySelector("textarea");
  if (box === null) throw new Error("no textarea");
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

  it("opens on the saved draft, reviews it, and files once every not-found topic is answered", () => {
    vi.stubGlobal("matchMedia", (query: string) => ({ matches: query.includes("reduce") }));
    render(<IngresoForm fixture={fixture} />);
    fireEvent.change(screen.getByLabelText("Tipología"), { target: { value: "ñ.3" } });
    const presentar = screen.getByRole("button", { name: "Presentar al SEA" });
    expect(presentar).toBeDisabled();

    fireEvent.click(screen.getByRole("button", { name: "Revisar con el agente" }));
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
    const liveReview = vi.fn(() =>
      Promise.resolve({ findings: [], model: "modelo-x", reason: "sin_precedentes" as const })
    );
    render(<IngresoForm fixture={fixture} liveReview={liveReview} />);
    if (redTheme === undefined) throw new Error("the fixture has no not-found topic");
    const c = chapterOf(redTheme);
    const box = screen.getByLabelText(`Cap. ${String(c.number)} · ${c.title}`);
    fireEvent.change(box, { target: { value: "Otro texto." } });
    await act(async () => {
      fireEvent.blur(box);
      await Promise.resolve();
    });
    expect(liveReview).toHaveBeenCalledWith(redTheme, "Otro texto.", {
      tipologia: fixture.subject.tipologia,
      comuna: fixture.subject.comuna,
      instrumento: fixture.subject.instrument,
    });
    expect(
      await within(field(redTheme)).findByText(/Revisión en vivo · modelo-x/)
    ).toBeInTheDocument();
  });

  it("passes updated project metadata to liveReview and omits empty fields", async () => {
    vi.stubGlobal("matchMedia", (query: string) => ({ matches: query.includes("reduce") }));
    const liveReview = vi.fn(() =>
      Promise.resolve({ findings: [], model: "modelo-x", reason: "sin_precedentes" as const })
    );
    render(<IngresoForm fixture={fixture} liveReview={liveReview} />);
    if (redTheme === undefined) throw new Error("the fixture has no not-found topic");
    fireEvent.change(screen.getByLabelText("Tipología"), { target: { value: "c" } });
    fireEvent.change(screen.getByLabelText("Comuna"), { target: { value: "Antofagasta" } });
    fireEvent.change(screen.getByLabelText("Instrumento"), { target: { value: "EIA" } });
    const box = textareaOf(redTheme);
    fireEvent.change(box, { target: { value: "Texto solar." } });
    await act(async () => {
      fireEvent.blur(box);
      await Promise.resolve();
    });
    expect(liveReview).toHaveBeenLastCalledWith(redTheme, "Texto solar.", {
      tipologia: "c",
      comuna: "Antofagasta",
      instrumento: "EIA",
    });

    fireEvent.click(screen.getByRole("button", { name: "Empezar un borrador en blanco" }));
    fireEvent.change(box, { target: { value: "Borrador sin datos." } });
    await act(async () => {
      fireEvent.blur(box);
      await Promise.resolve();
    });
    expect(liveReview).toHaveBeenLastCalledWith(redTheme, "Borrador sin datos.", {
      instrumento: "DIA",
    });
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

  // HIF-246 review: the gate reads only what each chapter shows for its current text.
  const ownText = (theme: ThemeId) => `Texto propio del titular para ${theme}.`;
  const fillOwnDia = () => {
    fireEvent.change(screen.getByLabelText("Nombre del proyecto"), { target: { value: "Mi DC" } });
    fireEvent.change(screen.getByLabelText("Tipología"), { target: { value: "ñ.3" } });
    fireEvent.change(screen.getByLabelText("Comuna"), { target: { value: "Pudahuel" } });
    for (const c of fixture.chapters) {
      fireEvent.change(textareaOf(c.id), {
        target: { value: ownText(c.id) },
      });
    }
  };
  const liveFinding = (theme: ThemeId, status: Finding["status"]): Finding => ({
    id: "live-R1",
    theme,
    status,
    advice: "Indica el consumo de agua de refrigeración.",
    where: null,
    precedent: { expediente: "X", project: "Precedente", problem_id: "R1", quote: "Cita." },
    weight: 1,
  });

  it("does not block own text on the recorded run's findings", async () => {
    vi.stubGlobal("matchMedia", (query: string) => ({ matches: query.includes("reduce") }));
    render(<IngresoForm fixture={fixture} />);
    fillOwnDia();
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Revisar con el agente" }));
      await Promise.resolve();
    });
    expect(screen.getByRole("button", { name: "Presentar al SEA" })).toBeEnabled();
  });

  it("blocks filing on a live not-found topic until it is answered", async () => {
    vi.stubGlobal("matchMedia", (query: string) => ({ matches: query.includes("reduce") }));
    if (redTheme === undefined) throw new Error("the fixture has no not-found topic");
    const theme = redTheme;
    const liveReview = vi.fn((t: ThemeId) =>
      Promise.resolve({
        findings: t === theme ? [liveFinding(t, "no_encontrado")] : [],
        model: "modelo-x",
        reason: "sin_precedentes" as const,
      })
    );
    render(<IngresoForm fixture={fixture} liveReview={liveReview} />);
    fillOwnDia();
    fireEvent.click(screen.getByRole("button", { name: "Revisar con el agente" }));
    const inField = within(field(theme));
    fireEvent.click(await inField.findByRole("button", { name: "Lo corregí" }));
    // The gate opens once every chapter's live review is back, not when this one answers.
    await waitFor(() => {
      expect(screen.getByRole("button", { name: "Presentar al SEA" })).toBeEnabled();
    });
    fireEvent.click(inField.getByRole("button", { name: "Deshacer" }));
    expect(screen.getByRole("button", { name: "Presentar al SEA" })).toBeDisabled();
  });

  it("asks again a live topic answered for an older text", async () => {
    vi.stubGlobal("matchMedia", (query: string) => ({ matches: query.includes("reduce") }));
    if (redTheme === undefined) throw new Error("the fixture has no not-found topic");
    const theme = redTheme;
    const liveReview = vi.fn((t: ThemeId) =>
      Promise.resolve({ findings: [liveFinding(t, "no_encontrado")], model: null, reason: null })
    );
    render(<IngresoForm fixture={fixture} liveReview={liveReview} />);
    const box = textareaOf(theme);
    fireEvent.change(box, { target: { value: "Primer texto." } });
    fireEvent.blur(box);
    const inField = within(field(theme));
    fireEvent.click(await inField.findByRole("button", { name: "Lo corregí" }));
    expect(inField.getByText("Lo corregiste")).toBeInTheDocument();
    fireEvent.change(box, { target: { value: "Segundo texto." } });
    fireEvent.blur(box);
    expect(await inField.findByRole("button", { name: "Lo corregí" })).toBeInTheDocument();
    expect(inField.queryByText("Lo corregiste")).not.toBeInTheDocument();
  });

  it("opens on the draft and can start a blank one", () => {
    render(<IngresoForm fixture={fixture} />);
    expect(screen.queryByRole("button", { name: /Cargar/ })).not.toBeInTheDocument();
    expect(screen.getByLabelText("Nombre del proyecto")).toHaveValue(fixture.subject.name);
    expect(
      screen.getByRole("heading", { name: `Borrador de ingreso · ${fixture.subject.name}` })
    ).toBeInTheDocument();
    const written = fixture.chapters.filter((c) => fixture.dia_excerpts?.[c.id]).length;
    expect(screen.getByText(new RegExp(`Guardado hoy · ${String(written)} cap`))).toBeVisible();
    if (redTheme === undefined) throw new Error("the fixture has no not-found topic");
    const box = textareaOf(redTheme);
    expect(box.value).toBe(fixture.dia_excerpts?.[redTheme]);

    fireEvent.click(screen.getByRole("button", { name: "Empezar un borrador en blanco" }));
    expect(box.value).toBe("");
    expect(screen.getByLabelText("Nombre del proyecto")).toHaveValue("");
    expect(within(field(redTheme)).getByText("Sin texto")).toBeInTheDocument();
    expect(screen.queryByText(/La DIA de ejemplo no trae texto/)).not.toBeInTheDocument();
  });
  it("shows where the project is and finds comparables on review", async () => {
    vi.stubGlobal("matchMedia", (query: string) => ({ matches: query.includes("reduce") }));
    render(<IngresoForm fixture={fixture} map={false} />);
    fireEvent.click(screen.getByRole("button", { name: "Revisar con el agente" }));
    expect(await screen.findByText(comparablesCaption(fixture))).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /prueba ciega/i })).toBeNull();

    fireEvent.change(screen.getByLabelText("Comuna"), { target: { value: "Antofagasta" } });
    expect(screen.getByText(OTHER_COMUNA)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Empezar un borrador en blanco" }));
    expect(screen.queryByText(OTHER_COMUNA)).toBeNull();
    expect(screen.queryByText(comparablesCaption(fixture))).toBeNull();
    // A blank draft forgets the earlier review: typing the comuna again shows the site only.
    fireEvent.change(screen.getByLabelText("Comuna"), {
      target: { value: fixture.subject.comuna },
    });
    expect(screen.queryByText(comparablesCaption(fixture))).toBeNull();
  });
});
