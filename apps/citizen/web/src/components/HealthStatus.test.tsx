import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { Health } from "@/api/client";

import { HealthStatus } from "./HealthStatus";

const ok: Health = { status: "ok", database: "ok" };

describe("HealthStatus", () => {
  it("shows the API and database status once loaded", async () => {
    render(<HealthStatus load={() => Promise.resolve(ok)} />);
    expect(await screen.findByText("API ok · database ok")).toBeInTheDocument();
  });

  it("shows an unreachable API as an error", async () => {
    render(
      <HealthStatus
        load={() => Promise.reject(new Error("The API or its database is unreachable"))}
      />
    );
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "The API or its database is unreachable"
    );
  });

  it("shows a loading state before the API answers", () => {
    render(<HealthStatus load={() => new Promise<Health>(() => undefined)} />);
    expect(screen.getByText("Loading…")).toBeInTheDocument();
  });
});
