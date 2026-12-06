import { beforeEach, describe, expect, it, vi } from "vitest";

import { listCaseDocuments, listCaseIcsaras, uploadCaseDocument } from "./client";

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

function lastRequest(): Request {
  const call = fetch.mock.lastCall;
  if (call === undefined) throw new Error("the client sent no request");
  return call[0];
}

const DOC = {
  id: 1,
  name: "Adenda 1.pdf",
  kind: "adenda",
  bytes: 9,
  sha256: "a".repeat(64),
  uploaded_at: "2026-12-06T05:00:00Z",
};

describe("a case's ICSARAs and documents (HIF-142)", () => {
  beforeEach(() => {
    fetch.mockReset();
  });

  it("sends the PDF itself as the body, with its name and kind in the query", async () => {
    answer(201, DOC);
    const pdf = new Blob(["%PDF-1.7"], { type: "application/pdf" });

    await expect(uploadCaseDocument(42, pdf, "Adenda 1.pdf", "adenda")).resolves.toEqual(DOC);

    const request = lastRequest();
    const url = new URL(request.url);
    expect(request.method).toBe("POST");
    expect(url.pathname).toBe("/api/cases/42/documents");
    expect(Object.fromEntries(url.searchParams)).toEqual({ name: "Adenda 1.pdf", kind: "adenda" });
    expect(request.headers.get("Content-Type")).toBe("application/pdf");
    expect(await request.text()).toBe("%PDF-1.7");
  });

  it("says why an upload was refused", async () => {
    answer(415, { detail: "el archivo no es un PDF" });
    await expect(uploadCaseDocument(42, new Blob(["x"]), "a.pdf", "other")).rejects.toThrow(
      "El archivo no es un PDF."
    );

    answer(500, { detail: "boom" });
    await expect(uploadCaseDocument(42, new Blob(["x"]), "a.pdf", "other")).rejects.toThrow(
      "No se pudo subir el documento."
    );
  });

  it("trims a name over 255 characters to 255, keeping its extension, instead of a 422", async () => {
    answer(201, DOC);
    const long = `${"á".repeat(300)}.pdf`;

    await uploadCaseDocument(42, new Blob(["%PDF-1.7"]), long, "adenda");

    const sentName = new URL(lastRequest().url).searchParams.get("name") ?? "";
    expect(Array.from(sentName)).toHaveLength(255);
    expect(sentName).toBe(`${"á".repeat(251)}.pdf`);
  });

  it("sends a name of 255 characters or fewer as it is", async () => {
    answer(201, DOC);
    const exact = `${"a".repeat(251)}.pdf`;
    await uploadCaseDocument(42, new Blob(["%PDF-1.7"]), exact, "adenda");
    expect(new URL(lastRequest().url).searchParams.get("name")).toBe(exact);
  });

  it("turns a failed list into an error, never an empty list", async () => {
    answer(404, { detail: "no case" });
    await expect(listCaseIcsaras(9)).rejects.toThrow(
      "No se pudieron cargar las observaciones del ICSARA."
    );
    answer(500, {});
    await expect(listCaseDocuments(9)).rejects.toThrow(
      "No se pudieron cargar los documentos del caso."
    );
  });
});
