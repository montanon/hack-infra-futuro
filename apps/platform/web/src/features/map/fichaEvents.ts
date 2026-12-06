import type { TimelineEvent } from "@hif/web/ui";

import type { Expediente, ExpedienteFicha } from "@/api/client";

/**
 * Turns an expediente's mined hitos into timeline events (HIF-51). Every hito is its own
 * span: it starts on the day its actuación is dated and ends on the day the next hito is
 * dated, so repeated etapas (a second ICSARA round) stay separate entries with their round.
 * Nothing is invented: an actuación without a date renders "sin dato"; a terminal hito
 * closes on its own day; a non-terminal last hito ends unknown — the artifact simply does
 * not say when the process stopped, and it is not claimed to be still running either.
 */
const TERMINAL_HITOS = new Set(["rca", "desistimiento"]);

const HITO_LABELS: Record<string, string> = {
  presentacion: "Presentación",
  admision: "Admisión",
  pac_inicio: "PAC",
  pac_cierre: "Cierre del PAC",
  ice: "ICE",
  rca: "RCA",
  desistimiento: "Desistimiento",
};

function hitoLabel(hito: string): { etapa: string; round: number | null } {
  const repeated = /^(icsara|adenda)_(\d+)$/.exec(hito);
  if (repeated !== null) {
    return {
      etapa: repeated[1] === "icsara" ? "ICSARA" : "Adenda",
      round: Number(repeated[2]),
    };
  }
  return { etapa: HITO_LABELS[hito] ?? hito, round: null };
}

export function packEvents(pack: Expediente): TimelineEvent[] {
  const dateByRow = new Map(pack.actuaciones.map((a) => [a.row, a.date]));
  // Hitos are keyed by name; their order is the row they point to.
  const hitos = Object.entries(pack.hitos).sort((a, b) => a[1] - b[1]);
  return hitos.map(([hito, row], index) => {
    const next = hitos[index + 1];
    const start = dateByRow.get(row) ?? null;
    const end =
      next !== undefined
        ? (dateByRow.get(next[1]) ?? null)
        : TERMINAL_HITOS.has(hito)
          ? start
          : null;
    const label = hitoLabel(hito);
    return { etapa: label.etapa, start, end, round: label.round };
  });
}

/**
 * The inventory carries exactly two dates: presentation and calificación. That is the whole
 * timeline of an unmined expediente — it is "en curso" only while it is still in
 * calificación with no decision yet, and a missing date is "sin dato", never a guess.
 */
export function inventoryEvents(expediente: ExpedienteFicha["expediente"]): TimelineEvent[] {
  return [
    {
      etapa: "Presentación → calificación",
      start: expediente.filed_on,
      end: expediente.qualified_on,
      open: expediente.qualified_on === null && expediente.listing_status === "En Calificación",
    },
  ];
}
