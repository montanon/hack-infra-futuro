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

  it("names every entry in natural language, letter excluded from the name itself", () => {
    for (const t of TIPOLOGIAS) {
      expect(t.letra.trim()).not.toBe("");
      expect(t.nombre.trim().length).toBeGreaterThan(3);
      expect(t.nombre).not.toContain(`${t.letra})`);
    }
  });

  it("includes the data-center entry the demo consulta is built around", () => {
    const datacenter = TIPOLOGIAS.find((t) => t.letra === "x.1");
    expect(datacenter?.nombre).toBe("Centro de almacenamiento de datos");
  });
});
