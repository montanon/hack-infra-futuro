// Which model run the precedent findings come from (HIF-246), or that they are sample data.
// Nuevo ingreso and the evaluador's Guía de revisión both show it next to the findings.
import type { PrecedentsFixture } from "./types";

import "./run-chip.css";

/** The run's date and time as Chile reads them, in the run's own time zone. */
function formatRun(recordedAt: string): { fecha: string; hora: string } {
  const date = new Date(recordedAt);
  const zone = { timeZone: "America/Santiago" } as const;
  return {
    fecha: date.toLocaleDateString("es-CL", {
      ...zone,
      day: "numeric",
      month: "long",
      year: "numeric",
    }),
    hora: date.toLocaleTimeString("es-CL", { ...zone, hour: "2-digit", minute: "2-digit" }),
  };
}

export function RunChip({ fixture }: { fixture: PrecedentsFixture }) {
  if (fixture.run.model === "STUB") {
    return (
      <p className="hif-run-chip" data-stub="true">
        Datos de ejemplo
      </p>
    );
  }
  // No model run recorded yet: say so instead of formatting an empty date.
  if (fixture.run.recorded_at === "" || Number.isNaN(Date.parse(fixture.run.recorded_at))) {
    return (
      <p className="hif-run-chip" data-stub="true">
        Aún no hay una corrida del modelo registrada para esta prueba.
      </p>
    );
  }
  const { fecha, hora } = formatRun(fixture.run.recorded_at);
  return (
    <p className="hif-run-chip">
      Experimento ejecutado el {fecha} a las {hora} con {fixture.run.model} sobre la DIA original de
      ST5. Esta pantalla reproduce ese resultado.
    </p>
  );
}
