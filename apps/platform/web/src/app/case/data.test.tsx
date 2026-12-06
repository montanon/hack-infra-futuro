import { createQueryClient, QueryProvider, useQuery } from "@hif/web/query";
import { renderHook, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";

import type { Case } from "@/api/client";

import { LIVE_MS, useCaseFrameData, type CaseFrameLoaders } from "./data";

function caseAt(mode: string, version: number): Case {
  return { id: 7, mode, version } as Case;
}

/** The case as first read, then as every later read finds it. */
function loaders(
  first: Case,
  later: Case,
  documentsLater = 0
): CaseFrameLoaders & { calls: Record<string, number> } {
  const calls = { case: 0, documents: 0 };
  return {
    calls,
    getCase: () => {
      calls.case += 1;
      return Promise.resolve(calls.case === 1 ? first : later);
    },
    getParticipation: () => Promise.resolve({ project_id: null, windows: [] } as never),
    getProject: () => Promise.reject(new Error("no project")),
    listDocuments: () => {
      calls.documents += 1;
      return Promise.resolve(
        Array.from({ length: calls.documents === 1 ? 0 : documentsLater }) as never
      );
    },
  };
}

function setup(first: Case, later: Case = first, documentsLater = 0) {
  const client = createQueryClient({ retry: false });
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryProvider client={client}>{children}</QueryProvider>
  );
  const frame = loaders(first, later, documentsLater);
  const roleQuery = vi.fn(() => Promise.resolve("role data"));
  const draftQuery = vi.fn(() => Promise.resolve("a draft"));
  renderHook(
    () => {
      useCaseFrameData(7, frame);
      // A role's own query about the same case (the titular's ICSARA list, say).
      useQuery({ queryKey: ["titular", "icsara", 7], queryFn: roleQuery });
      // The titular's answers to round 1: a form's draft, never refreshed under the person typing.
      useQuery({ queryKey: ["titular", "answers", 7, 1], queryFn: draftQuery });
    },
    { wrapper }
  );
  return { frame, roleQuery, draftQuery };
}

describe("useCaseFrameData while the case is live", () => {
  it("re-reads a simulation's case and documents on its own, and the role's queries once it moves", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      const { frame, roleQuery, draftQuery } = setup(
        caseAt("simulation", 1),
        caseAt("simulation", 2)
      );
      await waitFor(() => {
        expect(frame.calls.case).toBe(1);
      });
      expect(roleQuery).toHaveBeenCalledTimes(1);

      await vi.advanceTimersByTimeAsync(LIVE_MS + 10);

      await waitFor(() => {
        expect(frame.calls.case).toBe(2);
      });
      expect(frame.calls.documents).toBeGreaterThanOrEqual(2);
      await waitFor(() => {
        expect(roleQuery).toHaveBeenCalledTimes(2); // version 1 -> 2: the role's view follows
      });
      expect(draftQuery).toHaveBeenCalledTimes(1);
    } finally {
      vi.useRealTimers();
    }
  });

  it("refreshes the role's views when a file arrives with no step", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      const { roleQuery } = setup(caseAt("simulation", 4), caseAt("simulation", 4), 3);
      await waitFor(() => {
        expect(roleQuery).toHaveBeenCalledTimes(1);
      });

      await vi.advanceTimersByTimeAsync(LIVE_MS + 10);

      await waitFor(() => {
        expect(roleQuery).toHaveBeenCalledTimes(2); // same version, three new documents
      });
    } finally {
      vi.useRealTimers();
    }
  });

  it("leaves a real expediente alone: it never changes", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      const { frame } = setup(caseAt("replay", 30));
      await waitFor(() => {
        expect(frame.calls.case).toBe(1);
      });

      await vi.advanceTimersByTimeAsync(LIVE_MS * 3);

      expect(frame.calls.case).toBe(1);
      expect(frame.calls.documents).toBe(1);
    } finally {
      vi.useRealTimers();
    }
  });
});
