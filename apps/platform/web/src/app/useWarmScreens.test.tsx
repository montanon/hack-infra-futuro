import type { QueryClient } from "@hif/web/query";
import { QueryProvider } from "@hif/web/query";
import { renderHook } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { Screen } from "./screens";
import { WARM_FALLBACK_MS, useWarmScreens } from "./useWarmScreens";

const wrapper = ({ children }: { children: ReactNode }) => (
  <QueryProvider>{children}</QueryProvider>
);

function screens() {
  const uno = vi.fn<(client: QueryClient) => Promise<void>>(() => Promise.resolve());
  const dos = vi.fn<(client: QueryClient) => Promise<void>>(() => Promise.resolve());
  const list: Screen[] = [
    { id: "uno", label: "Uno", view: () => null, prefetch: uno },
    { id: "dos", label: "Dos", view: () => null, prefetch: dos },
    { id: "tres", label: "Tres", view: () => null },
  ];
  return { list, uno, dos };
}

function saveData(on: boolean) {
  Object.defineProperty(navigator, "connection", { value: { saveData: on }, configurable: true });
}

describe("useWarmScreens (HIF-247)", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    saveData(false);
  });
  afterEach(() => {
    vi.useRealTimers();
    Reflect.deleteProperty(navigator, "connection");
  });

  it("starts the other screens' chunks and data once the browser is idle, not before", () => {
    const { list, uno, dos } = screens();
    renderHook(
      () => {
        useWarmScreens(list, list[0]);
      },
      { wrapper }
    );
    expect(dos).not.toHaveBeenCalled();
    vi.advanceTimersByTime(WARM_FALLBACK_MS);
    expect(dos).toHaveBeenCalledTimes(1);
    // The opened screen starts its own data in App; warming leaves it alone.
    expect(uno).not.toHaveBeenCalled();
  });

  it("spends nothing for a visitor who asked to save data", () => {
    saveData(true);
    const { list, dos } = screens();
    renderHook(
      () => {
        useWarmScreens(list, list[0]);
      },
      { wrapper }
    );
    vi.advanceTimersByTime(WARM_FALLBACK_MS * 3);
    expect(dos).not.toHaveBeenCalled();
  });

  it("warms each screen once, however often the visitor moves between screens", () => {
    const { list, uno, dos } = screens();
    const { rerender } = renderHook(
      ({ at }: { at: Screen | undefined }) => {
        useWarmScreens(list, at);
      },
      {
        wrapper,
        initialProps: { at: list[0] },
      }
    );
    vi.advanceTimersByTime(WARM_FALLBACK_MS);
    rerender({ at: list[2] });
    vi.advanceTimersByTime(WARM_FALLBACK_MS);
    rerender({ at: list[0] });
    vi.advanceTimersByTime(WARM_FALLBACK_MS);
    expect(dos).toHaveBeenCalledTimes(1);
    expect(uno).toHaveBeenCalledTimes(1);
  });
});
