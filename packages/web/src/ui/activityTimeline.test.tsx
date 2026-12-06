// A vertical list of what happened, optionally grouped under headings, newest first as given.
import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { ActivityTimeline, type ActivityEntry } from ".";

const entries = (n: number): ActivityEntry[] =>
  Array.from({ length: n }, (_, i) => ({ id: String(i), title: `Paso ${String(i + 1)}` }));

describe("ActivityTimeline", () => {
  it("shows each entry's title, date and source line, in the order given", () => {
    render(
      <ActivityTimeline
        label="Historia"
        groups={[
          {
            items: [
              {
                id: "2",
                title: "El SEA emitió el ICSARA",
                date: "27 nov 2024",
                dateTime: "2024-11-27",
                meta: "RSEIA arts. 38, 50",
              },
              { id: "1", title: "El titular presentó el EIA" },
            ],
          },
        ]}
      />
    );
    const list = screen.getByRole("list", { name: "Historia" });
    const items = within(list).getAllByRole("listitem");
    expect(items[0]).toHaveTextContent("El SEA emitió el ICSARA");
    expect(items[0]).toHaveTextContent("RSEIA arts. 38, 50");
    expect(screen.getByText("27 nov 2024").tagName).toBe("TIME");
    expect(items[1]).toHaveTextContent("El titular presentó el EIA");
  });

  it("puts each group under its heading", () => {
    render(
      <ActivityTimeline
        label="Historia"
        groups={[
          { title: "ICSARA y Adenda", items: entries(2) },
          { title: "Admisión", items: entries(1) },
        ]}
      />
    );
    expect(screen.getByRole("heading", { name: "ICSARA y Adenda" })).toBeVisible();
    expect(screen.getByRole("heading", { name: "Admisión" })).toBeVisible();
    expect(screen.getAllByRole("listitem")).toHaveLength(3);
  });

  it("folds a long group and opens it with Ver los N pasos", () => {
    render(
      <ActivityTimeline
        label="Historia"
        groups={[{ title: "Evaluación", items: entries(48) }]}
        collapseAfter={5}
      />
    );
    expect(screen.getAllByRole("listitem")).toHaveLength(5);
    const more = screen.getByRole("button", { name: "Ver los 48 pasos" });
    expect(more).toHaveAttribute("aria-expanded", "false");
    fireEvent.click(more);
    expect(screen.getAllByRole("listitem")).toHaveLength(48);
    expect(screen.getByRole("button", { name: "Ver menos" })).toHaveAttribute(
      "aria-expanded",
      "true"
    );
  });

  it("is a named empty state when nothing happened yet", () => {
    render(<ActivityTimeline label="Historia" groups={[]} empty="Aún no hay pasos" />);
    expect(screen.getByText("Aún no hay pasos")).toBeVisible();
    expect(screen.queryByRole("list")).toBeNull();
  });
});
