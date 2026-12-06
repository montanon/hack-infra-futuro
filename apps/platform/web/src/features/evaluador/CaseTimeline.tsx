import { Badge, Card, EmptyState, Stack, Text } from "@hif/web/ui";

import type { TimelineEntry } from "./data";
import { actorLabel, eventLabel, stateLabel } from "./labels";

const recorded = new Intl.DateTimeFormat("es-CL", { dateStyle: "medium", timeStyle: "short" });
const occurred = new Intl.DateTimeFormat("es-CL", { dateStyle: "medium" });

/** When the step happened (a day, as e-SEIA dates it); when it was recorded if that is unknown. */
const when = (entry: TimelineEntry) =>
  entry.occurred_at === null
    ? recorded.format(new Date(entry.recorded_at))
    : occurred.format(new Date(entry.occurred_at));

function title(entry: TimelineEntry) {
  switch (entry.kind) {
    case "rejection":
      return `Rechazado: ${eventLabel(entry.event ?? "")}`;
    default:
      return eventLabel(entry.event ?? "");
  }
}

/** What happened to the case, oldest first, each step with its legal source. */
export function CaseTimeline({ entries }: { entries: readonly TimelineEntry[] }) {
  return (
    <Card title="Historia del caso">
      {entries.length === 0 ? (
        <EmptyState title="El caso aún no tiene pasos registrados" />
      ) : (
        <ol aria-label="Historia del caso">
          {entries.map((entry) =>
            entry.kind === "assumption" ? (
              // Not a kernel step: where a replay starts, and why, in the case's own words.
              <li key={entry.seq}>
                <Text size="sm" tone="muted">
                  {entry.legal_source ?? `Se asume la etapa ${stateLabel(entry.from_state)}`}
                </Text>
              </li>
            ) : (
              <li key={entry.seq}>
                <Stack gap={1}>
                  <Stack direction="row" gap={2} align="center">
                    <Text>{title(entry)}</Text>
                    {entry.to_state !== null && <Badge>{stateLabel(entry.to_state)}</Badge>}
                    {entry.inferred && <Badge tone="info">Inferido</Badge>}
                  </Stack>
                  <Text size="sm" tone="muted">
                    {[entry.actor === null ? null : actorLabel(entry.actor), when(entry)]
                      .filter(Boolean)
                      .join(" · ")}
                  </Text>
                  {entry.legal_source !== null && (
                    <Text size="sm">Fundamento: {entry.legal_source}</Text>
                  )}
                </Stack>
              </li>
            )
          )}
        </ol>
      )}
    </Card>
  );
}
