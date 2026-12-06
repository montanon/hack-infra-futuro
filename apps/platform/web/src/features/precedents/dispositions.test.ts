import { act, renderHook } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import {
  DISPOSITIONS_SLOT,
  parseDispositions,
  readyToFile,
  useDispositions,
  type Disposition,
} from "./dispositions";
import type { Finding, PrecedentsFixture } from "./types";

const finding = (id: string, status: Finding["status"]): Finding => ({
  id,
  theme: "pas",
  status,
  advice: `advice ${id}`,
  where: status === "no_encontrado" ? null : "Cap. 1",
  precedent: { expediente: "1", project: "P", problem_id: id, quote: "q" },
  weight: 1,
});

const fixtureWith = (findings: Finding[]) => ({ findings }) as unknown as PrecedentsFixture;

describe("readyToFile", () => {
  const fixture = fixtureWith([
    finding("a", "no_encontrado"),
    finding("b", "no_encontrado"),
    finding("c", "parcial"),
  ]);

  it("needs a disposition on every not-found finding, and only those", () => {
    expect(readyToFile(fixture, {})).toBe(false);
    expect(readyToFile(fixture, { a: "revisado", c: "revisado" })).toBe(false);
    expect(readyToFile(fixture, { a: "revisado", b: "descartado" })).toBe(true);
  });

  it("is ready when nothing was not found", () => {
    expect(readyToFile(fixtureWith([finding("c", "parcial")]), {})).toBe(true);
  });
});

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
