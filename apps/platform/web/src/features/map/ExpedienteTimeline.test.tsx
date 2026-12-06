import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { ExpedienteTimeline } from "./ExpedienteTimeline";

const rec = (date: string | null, kind: string, title: string, url: string | null = null) => ({
  date,
  kind,
  title,
  url,
});

const records = [
  rec("2014-03-01", "Adenda", "Adenda 1"),
  rec("2013-10-23", "DIA", "Declaración", "https://seia.test/doc/1"),
  rec(null, "recurso", "R-1", "https://seia.test/doc/2"),
  rec("2016-05-10", "Resolución", "RCA 12"),
];

const region = () => screen.getByRole("region", { name: "Línea de tiempo del expediente" });
const axis = () => screen.getByRole("list", { name: "Eje de tiempo del expediente" });

describe("ExpedienteTimeline", () => {
  it("selects the first dated event in chronological order and shows its card", () => {
    render(<ExpedienteTimeline records={records} />);
    expect(screen.getByText("23 oct 2013")).toBeInTheDocument();
    expect(screen.getByText("Declaración")).toBeInTheDocument();
    expect(screen.getByText("1 de 3")).toBeInTheDocument();
    const link = within(screen.getByRole("article")).getByRole("link", { name: "Ver documento" });
    expect(link).toHaveAttribute("href", "https://seia.test/doc/1");
    expect(link).toHaveAttribute("target", "_blank");
    expect(link).toHaveAttribute("rel", "noreferrer");
    expect(screen.getByRole("button", { name: "Anterior" })).toBeDisabled();
  });

  it("puts one marker per dated record on the axis, sorted, with the selected one current", () => {
    render(<ExpedienteTimeline records={records} />);
    const markers = within(axis()).getAllByRole("button");
    expect(markers).toHaveLength(3);
    expect(markers[0]).toHaveAccessibleName("23 oct 2013 · DIA");
    expect(markers[0]).toHaveAttribute("aria-current", "true");
    expect(markers[2]).toHaveAccessibleName("10 may 2016 · Resolución");
  });

  it("clicking a marker selects it", () => {
    render(<ExpedienteTimeline records={records} />);
    fireEvent.click(screen.getByRole("button", { name: "10 may 2016 · Resolución" }));
    expect(screen.getByText("RCA 12")).toBeInTheDocument();
    expect(screen.getByText("3 de 3")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Siguiente" })).toBeDisabled();
    expect(within(screen.getByRole("article")).queryByRole("link")).toBeNull();
  });

  it("Anterior, Siguiente and the arrow keys move the selection", () => {
    render(<ExpedienteTimeline records={records} />);
    fireEvent.click(screen.getByRole("button", { name: "Siguiente" }));
    expect(screen.getByText("2 de 3")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Anterior" }));
    expect(screen.getByText("1 de 3")).toBeInTheDocument();
    fireEvent.keyDown(region(), { key: "ArrowRight" });
    fireEvent.keyDown(region(), { key: "ArrowRight" });
    expect(screen.getByText("3 de 3")).toBeInTheDocument();
    fireEvent.keyDown(region(), { key: "ArrowRight" });
    expect(screen.getByText("3 de 3")).toBeInTheDocument();
    fireEvent.keyDown(region(), { key: "ArrowLeft" });
    expect(screen.getByText("2 de 3")).toBeInTheDocument();
  });

  it("lists undated records in a details, off the axis", () => {
    render(<ExpedienteTimeline records={records} />);
    const summary = screen.getByText("1 documento sin fecha");
    const details = summary.closest("details");
    expect(details).not.toBeNull();
    expect(details).toHaveTextContent("recurso · R-1");
    expect(within(axis()).queryByText(/R-1/)).toBeNull();
  });

  it("with only undated records shows just the list, no axis or card", () => {
    render(
      <ExpedienteTimeline records={[rec(null, "recurso", "R-1"), rec(null, "recurso", "R-2")]} />
    );
    expect(screen.getByText("2 documentos sin fecha")).toBeInTheDocument();
    expect(screen.queryByRole("list", { name: "Eje de tiempo del expediente" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Siguiente" })).toBeNull();
  });

  it("keeps the same event selected when records grow during a fetch", () => {
    const { rerender } = render(<ExpedienteTimeline records={records} />);
    fireEvent.click(screen.getByRole("button", { name: "Siguiente" }));
    expect(screen.getByText("Adenda 1")).toBeInTheDocument();
    rerender(<ExpedienteTimeline records={[rec("2010-01-01", "Inicio", "Antes"), ...records]} />);
    expect(screen.getByText("Adenda 1")).toBeInTheDocument();
    expect(screen.getByText("3 de 4")).toBeInTheDocument();
  });

  it("falls back to the first dated event when the selection disappears", () => {
    const { rerender } = render(<ExpedienteTimeline records={records} />);
    fireEvent.click(screen.getByRole("button", { name: "Siguiente" }));
    rerender(<ExpedienteTimeline records={[records[1] ?? rec(null, "x", "x")]} />);
    expect(screen.getByText("Declaración")).toBeInTheDocument();
    expect(screen.getByText("1 de 1")).toBeInTheDocument();
  });

  it("a single dated event disables both buttons", () => {
    render(<ExpedienteTimeline records={[rec("2020-01-01", "DIA", "Única")]} />);
    expect(screen.getByRole("button", { name: "Anterior" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Siguiente" })).toBeDisabled();
    expect(within(axis()).getAllByRole("button")).toHaveLength(1);
  });
});
