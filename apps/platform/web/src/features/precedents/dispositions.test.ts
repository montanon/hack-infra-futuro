import { act, renderHook } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import {
  DISPOSITIONS_SLOT,
  parseDispositions,
  useDispositions,
  type Disposition,
} from "./dispositions";

describe("useDispositions", () => {
  afterEach(() => {
    window.localStorage.clear();
  });

  it("persists a choice to localStorage and clears it with null", () => {
    const { result } = renderHook(() => useDispositions());
    act(() => {
      result.current.dispose("a", "revisado");
    });
    expect(result.current.dispositions).toEqual({ a: "revisado" });
    expect(JSON.parse(window.localStorage.getItem(DISPOSITIONS_SLOT) ?? "{}")).toEqual({
      a: "revisado",
    });

    act(() => {
      result.current.dispose("a", null);
    });
    expect(result.current.dispositions).toEqual({});
  });

  it("follows another tab through the storage event", () => {
    const { result } = renderHook(() => useDispositions());
    const next: Record<string, Disposition> = { b: "descartado" };
    act(() => {
      window.localStorage.setItem(DISPOSITIONS_SLOT, JSON.stringify(next));
      window.dispatchEvent(new StorageEvent("storage", { key: DISPOSITIONS_SLOT }));
    });
    expect(result.current.dispositions).toEqual(next);
  });

  it("reads a corrupt or foreign value as empty", () => {
    expect(parseDispositions("not json")).toEqual({});
    expect(parseDispositions('{"a":"maybe","b":"revisado"}')).toEqual({ b: "revisado" });
  });
});
