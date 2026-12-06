import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { EvaluadorAgentReview } from "./EvaluadorAgentReview";
import fixtureJson from "./fixture.json";
import { draftChapters, draftClipboardText, ICSARA_DRAFT_SLOT } from "./icsaraDraft";
import type { Submission } from "./submission";
import type { Finding, PrecedentsFixture } from "./types";

const base = fixtureJson as PrecedentsFixture;
const [c1, c2] = base.chapters;
if (c1 === undefined || c2 === undefined) throw new Error("the fixture has fewer than 2 chapters");

const quote = "El SEA pidió al precedente aclarar el consumo de agua.";
const finding = (id: string, theme: Finding["theme"], weight: number, draft?: string): Finding => ({
  id,
  theme,
  status: "no_encontrado",
  advice: `Consejo ${id}`,
  where: null,
  precedent: { expediente: "1", project: "Data Center SCL02", problem_id: id, quote },
  weight,
  ...(draft === undefined ? {} : { icsara_draft: draft }),
});

// Chapter 2 weighs more than chapter 1, so it comes first; within it the heavier card first.
const fixture: PrecedentsFixture = {
  ...base,
  findings: [
    finding("a", c1.id, 1, "Aclare el consumo de agua."),
    finding("b", c2.id, 3, "Informe la potencia instalada."),
    finding("c", c2.id, 5, "Describa el sistema de respaldo."),
    finding("d", c2.id, 1),
  ],
};

const submission = (dispositions: Submission["dispositions"]): Submission => ({
  submitted_at: "2026-12-06T10:05:00-03:00",
  project: { nombre: "ST5", instrumento: "DIA", tipologia: "ñ.3", comuna: "Pudahuel" },
  chapters: {},
  dispositions,
});

function stillMotion(still: boolean) {
  vi.stubGlobal("matchMedia", (q: string) => ({
    matches: still && q.includes("reduce"),
    addEventListener: () => undefined,
    removeEventListener: () => undefined,
  }));
}

const drafts = () => screen.getAllByText(/^(Aclare|Informe|Describa)/).map((n) => n.textContent);

describe("EvaluadorAgentReview", () => {
  beforeEach(() => {
    localStorage.clear();
    stillMotion(true);
  });
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.useRealTimers();
  });

  it("cascades chapter by chapter with timers, reaching every chapter", async () => {
    stillMotion(false);
    vi.useFakeTimers();
    const { container } = render(
      <EvaluadorAgentReview fixture={fixture} submission={submission({})} />
    );
    fireEvent.click(screen.getByRole("button", { name: "Revisar con el agente" }));
    expect(screen.getAllByText("En espera").length).toBeGreaterThan(0);
    expect(container.querySelectorAll("[data-status]")).toHaveLength(0);
    // One step per chapter: each job's end settles a promise before the next timer starts.
    await base.chapters.reduce(
      (prev) =>
        prev.then(() =>
          act(async () => {
            await vi.advanceTimersByTimeAsync(2_500);
          })
        ),
      Promise.resolve()
    );
    expect(screen.queryByText("En espera")).toBeNull();
    expect(container.querySelectorAll("[data-status]")).toHaveLength(base.chapters.length);
  });

  it("with reduced motion resolves at once; orders by weight, not by the titular's answers", () => {
    render(<EvaluadorAgentReview fixture={fixture} submission={submission({ a: "revisado" })} />);
    fireEvent.click(screen.getByRole("button", { name: "Revisar con el agente" }));
    expect(drafts()).toEqual([
      "Describa el sistema de respaldo.",
      "Informe la potencia instalada.",
      "Aclare el consumo de agua.",
    ]);
    expect(
      screen.getByText("Declarado por el titular (no verificado): Lo corrigió")
    ).toBeInTheDocument();
    expect(screen.getAllByText(/Base: lo que el SEA pidió a Data Center SCL02/)).toHaveLength(3);
    expect(screen.getByText(/No es un acto del SEA hasta que el evaluador lo emite/)).toBeVisible();
  });

  it("includes, edits, discards and undoes, counting and persisting the draft", () => {
    render(<EvaluadorAgentReview fixture={fixture} submission={submission({})} />);
    fireEvent.click(screen.getByRole("button", { name: "Revisar con el agente" }));
    const include = () => screen.getAllByRole("button", { name: "Incluir en el ICSARA" });
    fireEvent.click(include()[0]!);
    expect(screen.getByText(/^1 observación incluida/)).toBeInTheDocument();
    fireEvent.click(include()[0]!);
    expect(screen.getByText(/^2 observaciones incluidas/)).toBeInTheDocument();

    fireEvent.click(screen.getAllByRole("button", { name: "Editar" })[0]!);
    fireEvent.change(screen.getByLabelText("Texto de la observación"), {
      target: { value: "Texto editado." },
    });
    fireEvent.click(screen.getByRole("button", { name: "Guardar" }));
    expect(screen.getByText("Texto editado.")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Descartar" }));
    expect(screen.getByText(/^Descartada:/)).toBeInTheDocument();
    expect(screen.getByText(/^2 observaciones incluidas/)).toBeInTheDocument();

    const firstCard = screen.getByText("Texto editado.").closest("li") as HTMLElement;
    fireEvent.click(within(firstCard).getByRole("button", { name: "Deshacer" }));
    expect(screen.getByText(/^1 observación incluida/)).toBeInTheDocument();
    expect(localStorage.getItem(ICSARA_DRAFT_SLOT)).toContain("descartada");
  });

  it("copies the numbered draft grouped by chapter, and says Copiado", async () => {
    const writeText = vi.fn(() => Promise.resolve());
    vi.stubGlobal("navigator", { clipboard: { writeText } });
    render(<EvaluadorAgentReview fixture={fixture} submission={submission({})} />);
    fireEvent.click(screen.getByRole("button", { name: "Revisar con el agente" }));
    for (const b of screen.getAllByRole("button", { name: "Incluir en el ICSARA" })) {
      fireEvent.click(b);
    }
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Copiar borrador del ICSARA" }));
      await Promise.resolve();
    });
    expect(writeText).toHaveBeenCalledWith(
      `Cap. ${String(c2.number)} · ${c2.title}\n1. Describa el sistema de respaldo.\n` +
        `2. Informe la potencia instalada.\n\nCap. ${String(c1.number)} · ${c1.title}\n` +
        "1. Aclare el consumo de agua."
    );
    expect(screen.getByRole("button", { name: "Copiado" })).toBeInTheDocument();
  });

  it("leaves undecided and discarded topics out of the copied text", () => {
    const chapters = draftChapters(fixture);
    expect(draftClipboardText(chapters, {})).toBe("");
    expect(draftClipboardText(chapters, { a: { state: "descartada" } })).toBe("");
  });
});
