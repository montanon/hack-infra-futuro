import { Badge, Card, Stack, Text } from "@hif/web/ui";

import { stateLabel } from "./labels";
import "./titular.css";

/** One case waiting on the titular, as the list shows it. */
export interface CaseRow {
  id: number;
  project: string;
  state: string;
  /** A simulation is where the demo's live steps happen; a replay is real history. */
  simulation: boolean;
  /** Loaded from the SEIA snapshot rather than replayed step by step. */
  imported: boolean;
  /** ISO date-time of the case's last step. */
  lastStepAt: string;
  /** The next legal deadline, once the legal clock gives one. */
  due: Due | null;
}

export interface Due {
  /** ISO date. */
  on: string;
  businessDaysLeft: number | null;
}

const day = (iso: string) =>
  new Date(iso.length === 10 ? `${iso}T12:00:00` : iso).toLocaleDateString("es-CL", {
    day: "numeric",
    month: "long",
    year: "numeric",
  });

function DaysLeft({ days }: { days: number }) {
  const tone = days <= 5 ? "danger" : days <= 15 ? "warning" : "info";
  if (days < 0) return <Badge tone="danger">Plazo vencido</Badge>;
  return (
    <Badge tone={tone}>
      {days === 1 ? "Queda 1 día hábil" : `Quedan ${String(days)} días hábiles`}
    </Badge>
  );
}

function DueLine({ row }: { row: CaseRow }) {
  if (row.due === null) {
    return <Text tone="muted">Último paso: {day(row.lastStepAt)}</Text>;
  }
  return (
    <Stack direction="row" gap={2} align="center">
      <Text>Próximo plazo: {day(row.due.on)}</Text>
      {row.due.businessDaysLeft !== null && <DaysLeft days={row.due.businessDaysLeft} />}
    </Stack>
  );
}

/** The cases waiting on the titular, each with its state and what is due; one opens on click. */
export function CaseList({ rows, onOpen }: { rows: CaseRow[]; onOpen: (row: CaseRow) => void }) {
  return (
    <ul className="titular-list" aria-label="Mis proyectos">
      {rows.map((row) => (
        <li key={row.id}>
          <Card
            interactive
            title={
              <button
                type="button"
                className="titular-open"
                onClick={() => {
                  onOpen(row);
                }}
              >
                {row.project}
              </button>
            }
            actions={
              <Stack direction="row" gap={2}>
                {row.simulation && <Badge tone="warning">Simulación</Badge>}
                {row.imported && <Badge tone="neutral">Importado del SEIA</Badge>}
                <Badge tone="brand" dot>
                  {stateLabel(row.state)}
                </Badge>
              </Stack>
            }
          >
            <DueLine row={row} />
          </Card>
        </li>
      ))}
    </ul>
  );
}
