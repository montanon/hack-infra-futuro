import { beforeEach, describe, expect, it, vi } from "vitest";

import { findCases, getCaseParticipation, submitObservation } from "./participation";

// openapi-fetch keeps the fetch it finds when the client is created, so the stub goes in first.
const fetch = vi.hoisted(() => {
  const stub = vi.fn<(request: Request) => Promise<Response>>();
  vi.stubGlobal("fetch", stub);
  return stub;
});

function answer(status: number, body: unknown) {
  fetch.mockImplementationOnce(() =>
    Promise.resolve(
      new Response(JSON.stringify(body), {
        status,
        headers: { "Content-Type": "application/json" },
      })
    )
  );
}

function sent(): Request {
  const call = fetch.mock.lastCall;
  if (call === undefined) throw new Error("the client sent no request");
  return call[0];
}

beforeEach(() => {
  fetch.mockReset();
});

describe("getCaseParticipation", () => {
  it("reads the case's windows", async () => {
    const body = {
      case_id: 5,
      project_id: 9,
      project_name: "P",
      expediente_name: "E",
      windows: [],
    };
    answer(200, body);
    await expect(getCaseParticipation(5)).resolves.toEqual(body);
    expect(new URL(sent().url).pathname).toBe("/api/cases/5/participation");
  });

  it("says the case does not exist on a 404, and fails plainly otherwise", async () => {
    answer(404, { detail: "no case" });
    await expect(getCaseParticipation(5)).rejects.toThrow("Este caso no existe.");
    answer(500, {});
    await expect(getCaseParticipation(5)).rejects.toThrow(
      "No se pudo cargar la participación ciudadana."
    );
  });
});

describe("submitObservation", () => {
  it("posts the text and the key, and returns the observation", async () => {
    const observation = {
      id: 1,
      participation_process_id: 31,
      submitted_at: "2026-12-06T15:00:00Z",
    };
    answer(201, observation);
    await expect(submitObservation(5, 31, "Me preocupa el agua.", "k-1")).resolves.toEqual({
      ok: true,
      observation,
    });
    const request = sent();
    expect(request.method).toBe("POST");
    expect(new URL(request.url).pathname).toBe("/api/cases/5/participation/31/observations");
    await expect(request.json()).resolves.toEqual({
      text: "Me preocupa el agua.",
      idempotency_key: "k-1",
    });
  });

  it("resolves a 409 as a window that is not open", async () => {
    answer(409, { detail: "the window closed on 2026-03-05" });
    await expect(submitObservation(5, 31, "Me preocupa el agua.", "k-1")).resolves.toEqual({
      ok: false,
      reason: "not_open",
    });
  });

  it("throws on a 422 and on any other failure", async () => {
    answer(422, { detail: [] });
    await expect(submitObservation(5, 31, "corto", "k-1")).rejects.toThrow("entre 10 y 5000");
    answer(401, { detail: "missing token" });
    await expect(submitObservation(5, 31, "Me preocupa el agua.", "k-1")).rejects.toThrow(
      "Inicia sesión"
    );
    answer(503, {});
    await expect(submitObservation(5, 31, "Me preocupa el agua.", "k-1")).rejects.toThrow(
      "Inténtalo de nuevo"
    );
  });
});

describe("findCases", () => {
  it("sends the filters and returns the cases", async () => {
    answer(200, []);
    await expect(findCases({ seia_id: 2160211381, mode: "replay" })).resolves.toEqual([]);
    const url = new URL(sent().url);
    expect(url.pathname).toBe("/api/cases");
    expect(url.searchParams.get("seia_id")).toBe("2160211381");
    expect(url.searchParams.get("mode")).toBe("replay");
  });

  it("throws when the API fails", async () => {
    answer(500, {});
    await expect(findCases({ mode: "simulation" })).rejects.toThrow(
      "No se pudieron cargar los casos."
    );
  });
});
