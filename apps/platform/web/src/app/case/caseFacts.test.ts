import { describe, expect, it } from "vitest";

import { caseKind, nextDeadline, projectFacts, shortDay, simulationLabel } from "./caseFacts";
import { aCase, anExpediente, aProject, aWindow, assumption, step } from "./testFixtures";

describe("the case's kind", () => {
  it("names a replay the real expediente and a simulation a simulation", () => {
    expect(caseKind("replay")).toBe("real");
    expect(caseKind("simulation")).toBe("simulation");
    expect(caseKind("live")).toBeNull();
  });
});

describe("a simulation's label", () => {
  it("reads the fork's step from its assumption row", () => {
    const fork = aCase({
      id: 41,
      mode: "simulation",
      history: [assumption("simulación desde el paso 142 del expediente real #7"), step(2)],
    });
    expect(simulationLabel(fork)).toBe("#41 · desde el paso 142");
  });

  it("dates a seeded simulation by when it started", () => {
    const seeded = aCase({
      id: 38,
      mode: "simulation",
      history: [
        { ...assumption("Caso de demostración"), recorded_at: "2026-12-06T12:00:00Z" },
        step(2),
      ],
    });
    expect(simulationLabel(seeded)).toBe("#38 · iniciada el 6 dic");
  });

  it("has none for a real expediente", () => {
    expect(simulationLabel(aCase({ mode: "replay" }))).toBeNull();
  });
});

describe("the next deadline", () => {
  it("is the open participation's last day", () => {
    expect(nextDeadline([aWindow({ status: "open", closes_on: "2027-01-17" })])).toBe(
      "Participación ciudadana cierra el 17 de enero de 2027"
    );
  });

  it("ignores windows that take no observations, and closed ones", () => {
    expect(
      nextDeadline([
        aWindow({ kind: "pcpi", status: "open", closes_on: "2027-01-17" }),
        aWindow({ status: "closed", closes_on: "2026-01-17" }),
      ])
    ).toBeNull();
  });

  it("says when an upcoming participation opens", () => {
    expect(nextDeadline([aWindow({ status: "upcoming", opens_on: "2027-02-01" })])).toBe(
      "Participación ciudadana abre el 1 de febrero de 2027"
    );
  });
});

describe("the project's facts", () => {
  it("takes the instrument from the filing step and the titular from the expediente", () => {
    const facts = projectFacts(aProject(), [step(2, { event: "file_eia" })], null);
    expect(facts).toEqual({
      instrument: "EIA",
      titular: "Transelec S.A.",
      comunas: "Lo Barnechea, Colina",
      regions: "Metropolitana de Santiago",
    });
  });

  it("falls back to the case's expediente when no filing step is in the history", () => {
    const project = aProject({
      expedientes: [
        anExpediente({ name: "Otro", instrument: "EIA", titular_name: "Otro S.A." }),
        anExpediente({ name: "Este", instrument: "DIA", titular_name: "Este S.A." }),
      ],
    });
    expect(projectFacts(project, [], "Este")).toMatchObject({
      instrument: "DIA",
      titular: "Este S.A.",
    });
  });
});

describe("dates", () => {
  it("are short, in Chile", () => {
    expect(shortDay("2023-03-20T15:00:00Z")).toBe("20 mar 2023");
  });
});
