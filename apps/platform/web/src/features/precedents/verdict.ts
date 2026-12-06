// The verdict of the blind test, shared by the agent panel and the screen's call to action.
import type { PrecedentsFixture } from "./types";

/** The verdict sentence, singular or plural, from the not-found findings. */
export function verdictText(fixture: PrecedentsFixture): string {
  const n = fixture.findings.filter((f) => f.status === "no_encontrado").length;
  return n === 1
    ? "1 tema que el SEA pidió a un proyecto similar y que no encontramos en tu DIA. Puedes revisarlo o descartarlo."
    : `${String(n)} temas que el SEA pidió a un proyecto similar y que no encontramos en tu DIA. Puedes revisarlos o descartarlos.`;
}
