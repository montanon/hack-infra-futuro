import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { Item } from "@/api/client";

import { ItemList } from "./ItemList";

const item: Item = { id: 1, name: "first", created_at: "2026-11-29T00:00:00Z" };

describe("ItemList", () => {
  it("renders the items", async () => {
    render(<ItemList load={() => Promise.resolve([item])} />);
    expect(await screen.findByText("first")).toBeInTheDocument();
  });

  it("shows an empty state, not a blank screen", async () => {
    render(<ItemList load={() => Promise.resolve([])} />);
    expect(await screen.findByText("No items yet.")).toBeInTheDocument();
  });

  it("shows an API failure as an error, never as an empty list", async () => {
    render(<ItemList load={() => Promise.reject(new Error("Could not load items"))} />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Could not load items");
    expect(screen.queryByText("No items yet.")).not.toBeInTheDocument();
  });
});
