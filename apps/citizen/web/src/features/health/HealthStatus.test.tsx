import { renderWithQuery } from "@hif/web/testing";
import { screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import type { Health } from "@/api/client";

import { HealthStatus } from "./HealthStatus";

const getHealth = vi.hoisted(() => vi.fn<() => Promise<Health>>());
vi.mock("@/api/client", () => ({ getHealth }));

describe("HealthStatus", () => {
  it("shows the API and database status once loaded", async () => {
    getHealth.mockResolvedValue({ status: "ok", database: "ok" });
    renderWithQuery(<HealthStatus />);
    expect(await screen.findByText("API ok")).toBeInTheDocument();
    expect(screen.getByText("Database ok")).toBeInTheDocument();
  });

  it("shows an unreachable API as an error", async () => {
    getHealth.mockRejectedValue(new Error("The API or its database is unreachable"));
    renderWithQuery(<HealthStatus />);
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "The API or its database is unreachable"
    );
  });

  it("shows a loading state before the API answers", () => {
    getHealth.mockReturnValue(new Promise<Health>(() => undefined));
    renderWithQuery(<HealthStatus />);
    expect(screen.getByRole("status", { name: "Checking the API" })).toBeInTheDocument();
  });
});
