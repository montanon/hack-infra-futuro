import { Badge, Button, EmptyState, Stack } from "@hif/web/ui";

import { stateLabel } from "./labels";

/** A case to show in the demo: a simulation (live steps) or a replay of a real expediente. */
export interface DemoCase {
  id: number;
  project: string;
  state: string;
  simulation: boolean;
}

interface Props {
  cases: readonly DemoCase[];
  current: number | null;
  onPick: (caseId: number) => void;
}

/** The demo's cases, simulations first: one click opens a case in every column. */
export function DemoCasePicker({ cases, current, onPick }: Props) {
  if (cases.length === 0) return <EmptyState title="No hay casos de demostración cargados" />;
  const ordered = [...cases].sort(
    (a, b) => Number(b.simulation) - Number(a.simulation) || a.id - b.id
  );
  return (
    <Stack direction="row" gap={3} role="group" aria-label="Casos de demostración">
      {ordered.map((c) => (
        <Button
          key={c.id}
          variant={c.id === current ? "primary" : "secondary"}
          aria-pressed={c.id === current}
          onClick={() => {
            onPick(c.id);
          }}
          trailing={c.simulation ? <Badge tone="warning">simulación</Badge> : undefined}
        >
          {c.project} · {stateLabel(c.state)}
        </Button>
      ))}
    </Stack>
  );
}
