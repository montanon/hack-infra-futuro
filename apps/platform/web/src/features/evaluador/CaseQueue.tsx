import { Badge, EmptyState, Table, type Column } from "@hif/web/ui";

import { byDeadline, type QueueCase } from "./data";
import { stateLabel } from "./labels";

function daysLeft(days: number | null) {
  if (days === null) return <Badge>Sin plazo</Badge>;
  if (days < 0) return <Badge tone="danger">Vencido hace {-days} d.h.</Badge>;
  return <Badge tone={days <= 5 ? "warning" : "neutral"}>{days} d.h.</Badge>;
}

const COLUMNS: Column<QueueCase>[] = [
  { key: "project", header: "Proyecto", render: (c) => c.project },
  { key: "state", header: "Etapa", render: (c) => stateLabel(c.state) },
  {
    key: "deadline",
    header: "Días hábiles restantes",
    align: "end",
    render: (c) => daysLeft(c.businessDaysLeft),
  },
];

interface Props {
  cases: readonly QueueCase[];
  onOpen: (caseId: number) => void;
}

/** The cases waiting on me, nearest legal deadline first. */
export function CaseQueue({ cases, onOpen }: Props) {
  return (
    <Table
      caption="Casos que esperan tu decisión"
      columns={COLUMNS}
      rows={byDeadline(cases)}
      rowKey={(c) => String(c.id)}
      onRowClick={(c) => {
        onOpen(c.id);
      }}
      empty={<EmptyState title="No tienes casos pendientes" />}
    />
  );
}
