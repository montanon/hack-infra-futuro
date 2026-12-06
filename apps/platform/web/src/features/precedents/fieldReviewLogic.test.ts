import { describe, expect, it } from "vitest";

import {
  chapterReviewMs,
  chapterStatus,
  chapterSteps,
  chapterSummary,
  checkDatum,
  countLine,
  missingForSubmit,
  normalise,
  reviewChapter,
} from "./fieldReviewLogic";
import fixtureJson from "./fixture.json";
import type { Finding, PrecedentsFixture } from "./types";

const base = fixtureJson as PrecedentsFixture;

const finding = (id: string, status: Finding["status"], weight = 4): Finding => ({
  id,
  theme: "pas",
  status,
  advice: `Observación ${id}`,
  where: null,
  precedent: { expediente: "1", project: "Data Center X", problem_id: id, quote: "q" },
  weight,
});

const fixture: PrecedentsFixture = {
  ...base,
  findings: [finding("a", "cubierto"), finding("b", "parcial"), finding("c", "no_encontrado", 7)],
  dia_excerpts: { pas: "El proyecto  requiere\n el PAS 140." },
};

describe("datos checks", () => {
  it("asks for the required data and the tipología's format", () => {
    expect(checkDatum("comuna", " ")).toEqual({ ok: false, message: "Falta la comuna." });
    expect(checkDatum("nombre", "ST5")).toEqual({ ok: true });
    expect(checkDatum("tipologia", "ñ.3")).toEqual({ ok: true });
    expect(checkDatum("tipologia", "Ñ.12")).toEqual({ ok: true });
    expect(checkDatum("tipologia", "ñ3").ok).toBe(false);
    expect(checkDatum("tipologia", "").ok).toBe(false);
    expect(checkDatum("instrumento", "EIA").ok).toBe(false);
  });
});

describe("chapter review", () => {
  it("applies the recorded run only to the very text it read, whitespace aside", () => {
    expect(normalise("  a \n\t b ")).toBe("a b");
    expect(reviewChapter(fixture, "pas", "   ")).toEqual({ kind: "empty" });
    const same = reviewChapter(fixture, "pas", "El proyecto requiere el PAS 140.");
    expect(same.kind).toBe("recorded");
    expect(reviewChapter(fixture, "pas", "El proyecto requiere el PAS 142.")).toEqual({
      kind: "edited",
    });
    expect(reviewChapter(fixture, "art11", "texto")).toEqual({ kind: "unrecorded" });
  });

  it("is red while a not-found topic is open, amber with only partial ones, then answered", () => {
    const all = fixture.findings;
    expect(chapterStatus(all, {})).toBe("no_encontrado");
    expect(chapterStatus(all, { c: "revisado" })).toBe("parcial");
    expect(chapterStatus(all, { c: "revisado", b: "descartado" })).toBe("respondido");
    expect(chapterStatus([finding("a", "cubierto")], {})).toBe("sin_observaciones");
    expect(chapterSummary({ kind: "recorded", findings: all }, {})).toBe("observado");
    expect(chapterSummary({ kind: "edited" }, {})).toBe("editado");
    expect(chapterSummary({ kind: "empty" }, {})).toBe("vacio");
  });

  it("names real steps with the precedent rows of the theme", () => {
    const steps = chapterSteps(fixture, "pas");
    expect(steps[0]).toBe("Leyendo el capítulo…");
    expect(steps[1]).toMatch(/^Comparando con 7 solicitudes del SEA a /);
    expect(steps[2]).toBe("Buscando dónde lo respondes…");
    for (let n = 1; n <= 11; n++) {
      expect(chapterReviewMs(n)).toBeGreaterThanOrEqual(1200);
      expect(chapterReviewMs(n)).toBeLessThanOrEqual(2000);
    }
    expect(countLine(fixture.findings)).toBe("1 no encontrado · 1 parcial · 1 cubierto");
  });
});

describe("the submit gate", () => {
  it("lists what is missing, and nothing once all is reviewed and answered", () => {
    const datos = { nombre: "ST5", instrumento: "DIA", tipologia: "ñ.3", comuna: "Pudahuel" };
    const texts = { pas: "texto" };
    expect(
      missingForSubmit(fixture, { datos, reviewed: {}, texts, ready: false, pendingAnswers: 1 })
    ).toHaveLength(3);
    expect(
      missingForSubmit(fixture, {
        datos,
        reviewed: { ...datos, pas: "texto" },
        texts,
        ready: true,
        pendingAnswers: 0,
      })
    ).toEqual([]);
  });
});
