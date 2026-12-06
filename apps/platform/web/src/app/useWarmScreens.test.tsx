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

  it("starts the other screens' chunks and data once the browser is idle, not before", async () => {
    const { list, uno, dos } = screens();
    renderHook(
      () => {
        useWarmScreens(list, list[0]);
      },
      { wrapper }
    );
    expect(dos).not.toHaveBeenCalled();
    await vi.advanceTimersByTimeAsync(WARM_FALLBACK_MS);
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

  it("warms each screen once, and never the one App already opened, however the visitor moves", async () => {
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
    await vi.advanceTimersByTimeAsync(WARM_FALLBACK_MS);
    rerender({ at: list[2] });
    await vi.advanceTimersByTimeAsync(WARM_FALLBACK_MS);
    rerender({ at: list[0] });
    await vi.advanceTimersByTimeAsync(WARM_FALLBACK_MS);
    expect(dos).toHaveBeenCalledTimes(1);
    expect(uno).not.toHaveBeenCalled();
  });

  it("waits for the browser's idle callback where there is one", async () => {
    let idle: (() => void) | undefined;
    vi.stubGlobal("requestIdleCallback", (run: () => void) => {
      idle = run;
      return 1;
    });
    vi.stubGlobal("cancelIdleCallback", vi.fn());
    const { list, dos } = screens();
    const { unmount } = renderHook(
      () => {
        useWarmScreens(list, list[0]);
      },
      { wrapper }
    );
    vi.advanceTimersByTime(WARM_FALLBACK_MS * 3);
    expect(dos).not.toHaveBeenCalled();
    idle?.();
    await vi.advanceTimersByTimeAsync(0);
    expect(dos).toHaveBeenCalledTimes(1);
    unmount();
    vi.unstubAllGlobals();
  });

  it.each(["2g", "slow-2g"])("spends nothing on a %s link", (effectiveType) => {
    Object.defineProperty(navigator, "connection", {
      value: { effectiveType },
      configurable: true,
    });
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

  it("starts nothing once the frame is gone", () => {
    const { list, dos } = screens();
    const { unmount } = renderHook(
      () => {
        useWarmScreens(list, list[0]);
      },
      { wrapper }
    );
    unmount();
    vi.advanceTimersByTime(WARM_FALLBACK_MS * 3);
    expect(dos).not.toHaveBeenCalled();
  });

  it("warms only the screens the visitor can open", () => {
    const { list, dos } = screens();
    renderHook(
      () => {
        useWarmScreens(list.slice(0, 1), list[0]);
      },
      { wrapper }
    );
    vi.advanceTimersByTime(WARM_FALLBACK_MS * 3);
    expect(dos).not.toHaveBeenCalled();
  });

  it("swallows a warm-up that throws or rejects, and still warms the rest", async () => {
    const after = vi.fn<(client: QueryClient) => Promise<void>>(() => Promise.resolve());
    const list: Screen[] = [
      { id: "uno", label: "Uno", view: () => null },
      {
        id: "rota",
        label: "Rota",
        view: () => null,
        prefetch: () => {
          throw new Error("chunk");
        },
      },
      {
        id: "falla",
        label: "Falla",
        view: () => null,
        prefetch: () => Promise.reject(new Error("red")),
      },
      { id: "dos", label: "Dos", view: () => null, prefetch: after },
    ];
    renderHook(
      () => {
        useWarmScreens(list, list[0]);
      },
      { wrapper }
    );
    await vi.advanceTimersByTimeAsync(WARM_FALLBACK_MS);
    expect(after).toHaveBeenCalledTimes(1);
  });
});
