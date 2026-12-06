import { renderWithQuery } from "@hif/web/testing";
import { screen } from "@testing-library/react";
import { Suspense } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { SCREENS } from "./screens";

const client = vi.hoisted(() => ({
  getCase: vi.fn(),
  listCases: vi.fn(),
  newIdempotencyKey: vi.fn(),
  isFollowingCase: vi.fn(),
  setFollowingCase: vi.fn(),
}));
const participation = vi.hoisted(() => ({
  getCaseParticipation: vi.fn(),
  submitObservation: vi.fn(),
}));
vi.mock("@/api/client", () => client);
vi.mock("@/api/participation", () => participation);

afterEach(() => {
  window.history.replaceState(null, "", "/");
});

describe("the vecino screen in the app", () => {
  it("offers following the open case", async () => {
    client.getCase.mockResolvedValue({
      id: 5,
      state: "admitted",
      mode: "live",
      version: 1,
      facts: [],
      kernel_sha256: "a".repeat(64),
      history: [],
      enabled: [],
    });
    client.isFollowingCase.mockResolvedValue(false);
    participation.getCaseParticipation.mockResolvedValue({
      project_name: "Kimal",
      expediente_name: null,
      windows: [],
    });
    window.history.replaceState(null, "", "/?screen=vecino&caso=5");

    const View = SCREENS.find((s) => s.id === "vecino")?.view;
    expect(View).toBeDefined();
    if (View === undefined) return;
    renderWithQuery(
      <Suspense fallback={null}>
        <View />
      </Suspense>
    );

    expect(await screen.findByRole("button", { name: "Seguir este proyecto" })).toBeEnabled();
    expect(client.isFollowingCase).toHaveBeenCalledWith(5);
  });
});
