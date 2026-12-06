import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { Disposition } from "./dispositions";
import fixtureJson from "./fixture.json";
import { chapterAgentRows } from "./guideRows";
import { ReceivedFiling } from "./ReceivedFiling";
import type { Submission } from "./submission";
import type { PrecedentsFixture } from "./types";

const fixture = fixtureJson as PrecedentsFixture;

const submission = (dispositions: Record<string, Disposition>): Submission =>
  ({
    submitted_at: "2026-12-06T10:05:00-03:00",
    project: { nombre: "Datacenter ST5", instrumento: "DIA", tipologia: "ñ.3", comuna: "Pudahuel" },
    fields: [],
    chapters: {},
    dispositions,
  }) as unknown as Submission;

/** The chapter column, top to bottom. */
const chapterOrder = () =>
  screen
    .getAllByRole("row")
    .slice(1)
    .map((row) => within(row).getAllByRole("cell")[0]?.textContent);

describe("ReceivedFiling", () => {
  it("orders chapters by the agent's open items, whatever the titular declared", () => {
    const notFound = (theme: string) =>
      fixture.findings.filter((f) => f.theme === theme && f.status === "no_encontrado").length;
    const counts = chapterAgentRows(fixture).map((row) => notFound(row.chapter.id));
    expect(counts).toEqual([...counts].sort((a, b) => b - a));

    const { unmount } = render(<ReceivedFiling fixture={fixture} submission={submission({})} />);
    const before = chapterOrder();
    unmount();
    const all = Object.fromEntries(fixture.findings.map((f) => [f.id, "descartado" as const]));
    render(<ReceivedFiling fixture={fixture} submission={submission(all)} />);
    expect(chapterOrder()).toEqual(before);
    expect(before).toHaveLength(fixture.chapters.length);
  });

  it("shows the filing and the titular's answers collapsed as unverified", () => {
    const finding = fixture.findings.find((f) => f.status === "no_encontrado");
    if (finding === undefined) throw new Error("the fixture has no not-found finding");
    render(
      <ReceivedFiling fixture={fixture} submission={submission({ [finding.id]: "revisado" })} />
    );
    expect(screen.getByText("Ingreso recibido · Datacenter ST5")).toBeInTheDocument();
    expect(screen.getByText("Autorrevisión del titular adjunta")).toBeInTheDocument();
    expect(screen.getByText(/tipología ñ\.3 · Pudahuel · recibido el/)).toBeInTheDocument();
    expect(screen.getByText(/Declarado por el titular \(no verificado\)/)).toBeInTheDocument();
    expect(screen.getByText("Lo corrigió")).toBeInTheDocument();
  });

  it("without a filing says so and still shows the agent's evaluation", () => {
    render(<ReceivedFiling fixture={fixture} submission={null} />);
    expect(
      screen.getByText("Aún no hay un ingreso enviado desde Nuevo ingreso.")
    ).toBeInTheDocument();
    expect(screen.getByText("Evaluación del agente por capítulo")).toBeInTheDocument();
    expect(screen.queryByText("Autorrevisión del titular adjunta")).not.toBeInTheDocument();
  });
});
