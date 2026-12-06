import { describe, expect, it } from "vitest";

import {
  MAX_POLLS,
  downloadProgress,
  emptyMessage,
  observaciones,
  shouldPoll,
  summarize,
  summaryLine,
  type SimilarIndex,
} from "./similaresObservaciones";

const doc = (kind: string, date: string | null = "2022-01-01") => ({
  date,
  kind,
  title: kind,
  url: null,
});
const similar = (
  kinds: string[],
  fetch_status: SimilarIndex["fetch_status"] = null
): SimilarIndex => ({ documents: kinds.map((k) => doc(k)), fetch_status });

describe("summarize", () => {
  it("counts similars with observaciones, ICSARA rounds and rejections", () => {
    const similars = [
      similar(["ICSARA", "Adenda", "Solicitud de Aclaraciones"]),
      similar(["Resolución de Inadmisibilidad", "Oficio desfavorable"]),
      similar(["Adenda"]),
    ];
    const s = summarize(similars);
    expect(s).toEqual({ conObservaciones: 2, total: 3, icsara: 2, rechazos: 2 });
    expect(summaryLine(s)).toBe(
      "2 de 3 similares con observaciones · 2 rondas ICSARA en total · 2 rechazos o inadmisibilidades"
    );
  });
});

describe("observaciones", () => {
  it("keeps only the observing documents, by date, undated last", () => {
    const docs = [doc("ICSARA", null), doc("Adenda"), doc("ICSARA", "2021-01-01")];
    expect(observaciones(docs).map((d) => d.date)).toEqual(["2021-01-01", null]);
  });
});

describe("emptyMessage", () => {
  it("says what is going on for each state", () => {
    expect(emptyMessage(similar(["Adenda"]))).toBe("Sin observaciones en su índice");
    expect(emptyMessage(similar([], "running"))).toBe("Descargando su índice desde el e-SEIA…");
    expect(emptyMessage(similar([], "blocked"))).toBe(
      "No pudimos traer su índice (lo intentaremos de nuevo)"
    );
    expect(emptyMessage(similar([]))).toBe("Sin índice disponible");
  });
});

describe("polling", () => {
  it("counts done among the requested and stops when none is in flight", () => {
    const similars = [similar([], "done"), similar([], "running"), similar([], null)];
    expect(downloadProgress(similars)).toEqual({ requested: 2, done: 1, inFlight: 1 });
    expect(shouldPoll(similars, 0)).toBe(true);
    expect(shouldPoll([similar([], "done"), similar([], "failed")], 0)).toBe(false);
  });

  it("stops at the poll limit", () => {
    expect(shouldPoll([similar([], "pending")], MAX_POLLS)).toBe(false);
    expect(shouldPoll([similar([], "pending")], MAX_POLLS - 1)).toBe(true);
  });
});
