import { createQueryClient, QueryProvider } from "@hif/web/query";
import { renderHook, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";

import { useProfileSync } from "./data";

// The real client's contract: the sync resolves with nothing once the server accepts it.
vi.mock("@/api/client", () => ({ syncProfile: () => Promise.resolve(undefined) }));

describe("useProfileSync", () => {
  it("holds data once the profile is synced, so react-query has a value to cache", async () => {
    const client = createQueryClient({ retry: false });
    const wrapper = ({ children }: { children: ReactNode }) => (
      <QueryProvider client={client}>{children}</QueryProvider>
    );

    const { result } = renderHook(() => useProfileSync(), { wrapper });

    await waitFor(() => {
      expect(result.current.isSuccess).toBe(true);
    });
    expect(result.current.data).toBe(true);
  });
});
