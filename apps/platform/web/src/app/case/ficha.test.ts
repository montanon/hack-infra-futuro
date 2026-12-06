import { describe, expect, it } from "vitest";

import {
  calendarDays,
  evaluation,
  icsaraRounds,
  investmentLabel,
  legalTerm,
  placeLabel,
  placeName,
  seiaExpediente,
  typologyLabel,
} from "./ficha";
import { aProject, aCase, kimalProject, platformExpediente, step } from "./testFixtures";

const TODAY = new Date("2026-12-06T12:00:00Z");

describe("the ficha's facts", () => {
  it("counts Kimal's 744 calendar days from filing to qualification", () => {
    expect(calendarDays("2023-10-31", "2025-11-13")).toBe(744);
    const kimal = kimalProject();
    const result = evaluation(aCase({ mode: "replay" }), seiaExpediente(kimal, null), TODAY);
    expect(result).toEqual({
      days: 744,
      from: "31 de octubre de 2023",
      to: "13 de noviembre de 2025",
    });
  });

  it("counts to today while the expediente is not qualified", () => {
    const open = kimalProject().expedientes[0];
    const result = evaluation(
      aCase({ mode: "replay" }),
      open === undefined ? null : { ...open, filed_on: "2026-11-06", qualified_on: null },
      TODAY
    );
    expect(result).toMatchObject({ days: 30, to: null });
  });

  it("reads a simulation's days from its own steps, not the real expediente", () => {
    const sim = aCase({
      mode: "simulation",
      history: [
        step(2, { event: "file_eia", occurred_at: "2026-11-26T10:00:00Z" }),
        step(3, { event: "admit", occurred_at: "2026-11-28T10:00:00Z" }),
      ],
    });
    expect(evaluation(sim, seiaExpediente(kimalProject(), null), TODAY)?.days).toBe(10);
    expect(evaluation(aCase({ mode: "simulation" }), null, TODAY)).toBeNull();
  });

  it("prefers the listed expediente over a simulation's empty one", () => {
    const kimal = kimalProject();
    const project = {
      ...kimal,
      expedientes: [platformExpediente("Sim #41"), ...kimal.expedientes],
    };
    expect(seiaExpediente(project, "Sim #41")?.titular_name).toBe("Conexión Kimal Lo Aguirre S.A");
  });

  it("formats the investment in millions of dollars, es-CL", () => {
    expect(investmentLabel("1480000000.0")).toBe("US$ 1.480 millones");
    expect(investmentLabel("2500000")).toBe("US$ 2,5 millones");
    expect(investmentLabel(null)).toBeNull();
    expect(investmentLabel("0")).toBeNull();
  });

  it("counts regions and comunas, leaving out what is missing", () => {
    expect(placeLabel(kimalProject())).toBe("5 regiones · 35 comunas");
    expect(placeLabel(aProject({ regions: [] }))).toBe("2 comunas");
    expect(placeLabel(aProject({ regions: [], comunas: [] }))).toBeNull();
  });

  it("drops the typology's letter", () => {
    expect(typologyLabel("b.1) Líneas de transmisión eléctrica de alto voltaje")).toBe(
      "Líneas de transmisión eléctrica de alto voltaje"
    );
    expect(typologyLabel(null)).toBeNull();
  });

  it("cites the legal term by instrument", () => {
    expect(legalTerm("EIA").value).toBe("120 días hábiles");
    expect(legalTerm("EIA").hint).toContain("arts. 15 y 16");
    expect(legalTerm("DIA").value).toBe("60 días hábiles");
    expect(legalTerm("DIA").hint).toContain("arts. 18 y 19");
  });

  it("counts the ICSARA rounds in the history", () => {
    expect(
      icsaraRounds([
        step(2, { event: "issue_icsara" }),
        step(3),
        step(4, { event: "issue_icsara" }),
      ])
    ).toBe(2);
  });
});

describe("a place's name", () => {
  it("reads the API's uppercase names in Spanish title case, particles lowercase, accents kept", () => {
    expect(placeName("ANTOFAGASTA")).toBe("Antofagasta");
    expect(placeName("METROPOLITANA DE SANTIAGO")).toBe("Metropolitana de Santiago");
    expect(placeName("PEDRO AGUIRRE CERDA")).toBe("Pedro Aguirre Cerda");
    expect(placeName("AISÉN DEL GRAL. CARLOS IBÁÑEZ DEL CAMPO")).toBe(
      "Aisén del Gral. Carlos Ibáñez del Campo"
    );
    expect(placeName("LIBERTADOR GENERAL BERNARDO O'HIGGINS")).toBe(
      "Libertador General Bernardo O'Higgins"
    );
    expect(placeName("LOS ÁNGELES")).toBe("Los Ángeles");
    expect(placeName("ARICA Y PARINACOTA")).toBe("Arica y Parinacota");
    expect(placeName("LA FLORIDA")).toBe("La Florida");
    expect(placeName("TIL-TIL")).toBe("Til-Til");
  });

  it("leaves a name already in title case as it is", () => {
    expect(placeName("Metropolitana de Santiago")).toBe("Metropolitana de Santiago");
    expect(placeName("Lo Barnechea")).toBe("Lo Barnechea");
  });
});
