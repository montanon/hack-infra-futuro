import { useQuery } from "@tanstack/react-query";
import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { renderWithQuery } from "../testing";
import { QueryView } from "./QueryView";

function Items({ load }: { load: () => Promise<string[]> }) {
  const query = useQuery({ queryKey: ["items"], queryFn: load });
  return (
    <QueryView query={query} isEmpty={(items) => items.length === 0}>
      {(items) => <p>{items.join(", ")}</p>}
    </QueryView>
  );
}

describe("QueryView", () => {
  it("shows a skeleton while loading", () => {
    renderWithQuery(<Items load={() => new Promise(() => undefined)} />);
    expect(screen.getByRole("status", { name: "Cargando" })).toBeInTheDocument();
  });

  it("shows the data", async () => {
    renderWithQuery(<Items load={() => Promise.resolve(["a", "b"])} />);
    expect(await screen.findByText("a, b")).toBeInTheDocument();
  });

  it("shows empty data as empty, not as an error", async () => {
    renderWithQuery(<Items load={() => Promise.resolve([])} />);
    expect(await screen.findByText("Aún no hay nada aquí")).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("shows a failure as an error with a retry, never as empty", async () => {
    renderWithQuery(<Items load={() => Promise.reject(new Error("API down"))} />);
    expect(await screen.findByRole("alert")).toHaveTextContent("API down");
    expect(screen.getByRole("button", { name: "Reintentar" })).toBeInTheDocument();
    expect(screen.queryByText("Aún no hay nada aquí")).not.toBeInTheDocument();
  });
});
