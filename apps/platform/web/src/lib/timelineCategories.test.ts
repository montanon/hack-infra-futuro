import { describe, expect, it } from "vitest";

import { categorize } from "./timelineCategories";

describe("categorize", () => {
  it.each([
    ["Oficio pronunciamiento conforme sobre adenda", "conforme"],
    ["Oficio pronunciamiento con observaciones al EIA", "observaciones"],
    ["Oficio pronunciamiento con observaciones sobre adenda", "observaciones"],
    [
      "Informe consolidado de solicitud de aclaraciones, rectificaciones y/o ampliaciones al EIA (ICSARA)",
      "observaciones",
    ],
    ["Adenda", "titular"],
    ["Documento", "otro"],
    ["Estudio de impacto ambiental", "titular"],
    ["Oficio pronunciamiento conforme sobre EIA", "conforme"],
    ["Oficio no participación en la evaluación", "otro"],
    ["Resolución de ampliación de plazo", "hito"],
    ["Informe consolidado de la evaluación de impacto ambiental (ICE)", "hito"],
    ["Resolución de calificación ambiental que rechaza", "observaciones"],
    ["Resolución de calificación ambiental favorable", "conforme"],
    ["Observaciones ciudadanas PAC", "participacion"],
    ["Proceso de participación ciudadana", "participacion"],
    ["Declaración de impacto ambiental", "titular"],
  ] as const)("%s -> %s", (kind, expected) => {
    expect(categorize(kind)).toBe(expected);
  });

  it("ignores case and accents", () => {
    expect(categorize("RESOLUCIÓN DE AMPLIACIÓN DE PLAZO")).toBe("hito");
    expect(categorize("resolucion de ampliacion de plazo")).toBe("hito");
    expect(categorize("OFICIO NO PARTICIPACIÓN EN LA EVALUACIÓN")).toBe("otro");
  });

  it("matches pac only as a whole word", () => {
    expect(categorize("Informe PAC")).toBe("participacion");
    expect(categorize("Impacto")).toBe("otro");
  });
});
