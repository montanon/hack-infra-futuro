import { QueryProvider } from "@hif/web/query";
import { renderHook, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";

import type { AuthConfig } from "@/api/client";

import { useGroups } from "./data";

const config = vi.hoisted((): { current: AuthConfig } => ({ current: { mode: "disabled" } }));
const me = vi.hoisted(() => ({ get: vi.fn() }));

vi.mock("@/api/client", () => ({
  getAuthConfig: () => Promise.resolve(config.current),
  getMe: me.get,
  setAccessTokenSource: vi.fn(),
}));

const wrapper = ({ children }: { children: ReactNode }) => (
  <QueryProvider>{children}</QueryProvider>
);

describe("useGroups", () => {
  it("returns the signed-in user's groups from GET /api/me", async () => {
    config.current = { mode: "dev", email: "dev@localhost" };
    me.get.mockResolvedValue({
      sub: "dev",
      username: "dev",
      email: "dev@localhost",
      groups: ["titular"],
      scopes: [],
    });
    const { result } = renderHook(() => useGroups(), { wrapper });
    await waitFor(() => {
      expect(result.current).toEqual(["titular"]);
    });
  });

  it("is undefined and asks nothing when sign-in is off", async () => {
    config.current = { mode: "disabled" };
    me.get.mockClear();
    const { result } = renderHook(() => useGroups(), { wrapper });
    await new Promise((r) => setTimeout(r, 20));
    expect(result.current).toBeUndefined();
    expect(me.get).not.toHaveBeenCalled();
  });
});
