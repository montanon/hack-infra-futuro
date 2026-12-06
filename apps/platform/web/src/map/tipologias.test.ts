import { describe, expect, it } from "vitest";

import { TIPOLOGIAS } from "./tipologias";

describe("tipologias catalog", () => {
  it("covers the whole official catalog: every Article 10 letter family is present", () => {
    const families = new Set(TIPOLOGIAS.map((t) => t.letra.split(".")[0]));
    for (const family of [
      "a",
      "b",
      "c",
      "d",
      "e",
      "f",
      "g",
      "h",
      "i",
      "j",
      "k",
      "l",
      "m",
      "n",
      "ñ",
      "o",
      "p",
      "q",
      "r",
      "s",
    ]) {
      expect(families.has(family), `missing letter family ${family}`).toBe(true);
    }
  });

  it("never repeats a letter: what the combobox fixes is unambiguous", () => {
    const letters = TIPOLOGIAS.map((t) => t.letra);
    expect(new Set(letters).size).toBe(letters.length);
  });

  it("names each entry distinctly, except the documented a.5/a.7 list-version duplicate", () => {
    const byNombre = new Map<string, string[]>();
    for (const t of TIPOLOGIAS) {
      byNombre.set(t.nombre, [...(byNombre.get(t.nombre) ?? []), t.letra]);
    }
    const duplicated = [...byNombre.entries()].filter(([, letras]) => letras.length > 1);
    // Upstream e-SEIA ships two list versions where acueductos is a.5 in one and a.7 in the
    // other (corpus seia/tipologia-lists.md): the only sanctioned duplicate.
    expect(duplicated).toEqual([["Acueductos", ["a.5", "a.7"]]]);
  });

  it("names every entry in natural language, letter excluded from the name itself", () => {
    for (const t of TIPOLOGIAS) {
      expect(t.letra.trim()).not.toBe("");
      expect(t.nombre.trim().length).toBeGreaterThan(3);
      expect(t.nombre).not.toContain(`${t.letra})`);
    }
  });

  it("follows RSEIA art. 3 for the radioactive letters: ñ.6 production, ñ.7 transport", () => {
    const byLetra = new Map(TIPOLOGIAS.map((t) => [t.letra, t.nombre]));
    // RSEIA art. 3 (DS 40/2012 MMA, consolidated text): ñ.6 is the production, storage,
    // disposal or reuse of radioactive substances; ñ.7 is their overland transport.
    expect(byLetra.get("ñ.6")).toBe("Producción o manejo de sustancias radiactivas");
    expect(byLetra.get("ñ.7")).toBe("Transporte terrestre de sustancias radiactivas");
  });

  it("includes the data-center entry the demo consulta is built around", () => {
    const datacenter = TIPOLOGIAS.find((t) => t.letra === "x.1");
    expect(datacenter?.nombre).toBe("Centro de almacenamiento de datos");
  });
});
