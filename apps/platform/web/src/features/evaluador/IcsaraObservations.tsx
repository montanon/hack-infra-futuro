import { EmptyState, Stack, Table, Text, type Column } from "@hif/web/ui";

import type { IcsaraObservation } from "./data";

const COLUMNS: Column<IcsaraObservation>[] = [
  { key: "chapter", header: "Capítulo", render: (o) => o.chapter },
  { key: "number", header: "N°", render: (o) => o.number },
  {
    key: "text",
    header: "Observación",
    render: (o) => o.text ?? <Text tone="muted">Texto no cargado</Text>,
  },
];

/** The observations of the ICSARA just issued, from the S5 tables. */
export function IcsaraObservations({
  observations,
}: {
  observations: readonly IcsaraObservation[];
}) {
  return (
    <Stack gap={2}>
      <Text tone="muted">{observations.length} observaciones</Text>
      <Table
        caption="Observaciones del ICSARA"
        columns={COLUMNS}
        rows={[...observations]}
        rowKey={(o) => o.key}
        empty={<EmptyState title="Este ICSARA aún no tiene observaciones cargadas" />}
      />
    </Stack>
  );
}
