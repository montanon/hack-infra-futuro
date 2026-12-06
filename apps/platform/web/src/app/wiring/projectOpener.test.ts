import { beforeEach, describe, expect, it, vi } from "vitest";

import { projectOpener } from "./projectOpener";

const params = () => new URLSearchParams(window.location.search);

describe("the map's «Ver el proyecto», composed by app/", () => {
  beforeEach(() => {
    window.history.replaceState(null, "", "/?screen=mapa");
  });

  it.each([
    ["vecino", "vecino"],
    ["titular", "titular"],
    ["evaluador", "evaluador"],
  ] as const)("opens the project's real case on the %s's case page", async (role, home) => {
    const find = vi.fn(() => Promise.resolve(42));
    const moved = vi.fn();
    window.addEventListener("popstate", moved, { once: true });

    await expect(projectOpener(role, find)(2147000000)).resolves.toBe(true);

    expect(find).toHaveBeenCalledWith(2147000000);
    expect(params().get("screen")).toBe(home);
    expect(params().get("caso")).toBe("42");
    expect(moved).toHaveBeenCalled();
  });

  it("stays on the map and says so when the project has no case", async () => {
    const opened = await projectOpener("vecino", () => Promise.resolve(null))(55);

    expect(opened).toBe(false);
    expect(params().get("screen")).toBe("mapa");
    expect(params().has("caso")).toBe(false);
  });

  it("sends a signed-out visitor to ingresar without looking the case up", async () => {
    const find = vi.fn(() => Promise.resolve(42));

    await expect(projectOpener(null, find)(55)).resolves.toBe(true);

    expect(find).not.toHaveBeenCalled();
    expect(params().get("screen")).toBe("ingresar");
  });
});
