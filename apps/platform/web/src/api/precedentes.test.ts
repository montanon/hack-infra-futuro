import { beforeEach, describe, expect, it, vi } from "vitest";

import { reviewField } from "./precedentes";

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

beforeEach(() => {
  fetch.mockReset();
});

describe("reviewField", () => {
  it("posts the theme and text and returns the findings", async () => {
    answer(200, { findings: [], model: null, reason: "sin_precedentes" });

    await expect(reviewField("normativa", "Mi texto")).resolves.toEqual({
      findings: [],
      model: null,
      reason: "sin_precedentes",
    });
    const call = fetch.mock.lastCall;
    if (call === undefined) throw new Error("the client sent no request");
    const request = call[0];
    expect(request.method).toBe("POST");
    expect(new URL(request.url).pathname).toBe("/api/precedentes/revision-campo");
    expect(await request.json()).toEqual({ theme: "normativa", text: "Mi texto" });
  });

  it("forwards optional project metadata and omits blank fields", async () => {
    answer(200, { findings: [], model: null, reason: "sin_precedentes" });

    await reviewField("normativa", "Mi texto", {
      tipologia: " c ",
      comuna: "Antofagasta",
      instrumento: "EIA",
    });
    const first = fetch.mock.lastCall?.[0];
    if (first === undefined) throw new Error("the client sent no request");
    expect(await first.json()).toEqual({
      theme: "normativa",
      text: "Mi texto",
      tipologia: "c",
      comuna: "Antofagasta",
      instrumento: "EIA",
    });

    answer(200, { findings: [], model: null, reason: "sin_precedentes" });
    await reviewField("normativa", "Mi texto", {
      tipologia: "   ",
      comuna: "",
      instrumento: "DIA",
    });
    const second = fetch.mock.lastCall?.[0];
    if (second === undefined) throw new Error("the client sent no request");
    expect(await second.json()).toEqual({
      theme: "normativa",
      text: "Mi texto",
      instrumento: "DIA",
    });
  });

  it("throws instead of returning an empty review when the agent returns nothing usable", async () => {
    answer(502, { detail: "El agente no devolvió observaciones utilizables" });

    await expect(reviewField("normativa", "Mi texto")).rejects.toThrow("no está disponible");
  });

  it("says the agent is unavailable on a 503", async () => {
    answer(503, { detail: "the language model is unavailable, try again shortly" });

    await expect(reviewField("normativa", "Mi texto")).rejects.toThrow("no está disponible");
  });
});
