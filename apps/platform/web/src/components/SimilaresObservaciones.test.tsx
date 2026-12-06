import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { Similar } from "@/api/client";
import { fullReport } from "@/test/similaresFixtures";

import { SimilaresObservaciones } from "./SimilaresObservaciones";
import { reportToMarkdown } from "./similaresReportMarkdown";

function similar(id: string, overrides: Partial<Similar>): Similar {
  return { ...fullReport().similars[1]!, id_expediente: id, name: `Proyecto ${id}`, ...overrides };
}

const doc = (kind: string, date: string | null, url: string | null = null) => ({
  date,
  kind,
  title: kind,
  url,
});

const similars: Similar[] = [
  similar("1", {
    documents: [
      doc("Resolución de Inadmisibilidad", "2022-05-01"),
      doc("ICSARA", "2021-03-02", "https://seia.example/icsara"),
      doc("Adenda", "2021-09-01"),
    ],
    fetch_status: "done",
  }),
  similar("2", { documents: [doc("Adenda", "2020-01-01")], fetch_status: "done" }),
  similar("3", { fetch_status: "running" }),
  similar("4", { fetch_status: "failed" }),
  similar("5", {}),
];

describe("SimilaresObservaciones", () => {
  it("summarizes and lists the observing documents by date with a link", () => {
    render(<SimilaresObservaciones similars={similars} />);
    expect(
      screen.getByText(
        "1 de 5 similares con observaciones · 1 rondas ICSARA en total · 1 rechazos o inadmisibilidades"
      )
    ).toBeInTheDocument();
    const first = within(screen.getByTestId("observaciones-1"));
    const items = first.getAllByRole("listitem").map((li) => li.textContent);
    expect(items[0]).toContain("2021-03-02 · ICSARA");
    expect(items[1]).toContain("2022-05-01 · Resolución de Inadmisibilidad");
    const link = first.getByRole("link", { name: "Ver documento" });
    expect(link).toHaveAttribute("href", "https://seia.example/icsara");
    expect(link).toHaveAttribute("target", "_blank");
    expect(link).toHaveAttribute("rel", "noreferrer");
    expect(first.getAllByText("Observaciones o rechazo")[0]).toHaveAttribute(
      "data-category",
      "observaciones"
    );
  });

  it("says why a similar has nothing to show", () => {
    render(<SimilaresObservaciones similars={similars} />);
    expect(
      within(screen.getByTestId("observaciones-2")).getByText("Sin observaciones en su índice")
    ).toBeInTheDocument();
    expect(
      within(screen.getByTestId("observaciones-3")).getByText(
        "Descargando su índice desde el e-SEIA…"
      )
    ).toBeInTheDocument();
    expect(
      within(screen.getByTestId("observaciones-4")).getByText(
        "No pudimos traer su índice (lo intentaremos de nuevo)"
      )
    ).toBeInTheDocument();
    expect(
      within(screen.getByTestId("observaciones-5")).getByText("Sin índice disponible")
    ).toBeInTheDocument();
  });

  it("shows the download progress while an index is in flight", () => {
    render(<SimilaresObservaciones similars={similars} />);
    expect(screen.getByRole("status")).toHaveTextContent(
      "Descargando documentos de los similares: 2 de 4"
    );
  });

  it("goes into the markdown export", () => {
    const markdown = reportToMarkdown({ ...fullReport(), similars });
    expect(markdown).toMatch(/## \d\. Observaciones y rechazos de los similares/);
    expect(markdown).toContain(
      "- 2021-03-02 · ICSARA — [Ver documento](https://seia.example/icsara)"
    );
    expect(markdown).toContain("Sin índice disponible");
  });
});
