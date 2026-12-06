import { Badge, Card, Notice, Stack, Text } from "@hif/web/ui";
import { useId, useState, type ReactNode } from "react";

import { takesObservations, type ParticipationWindow } from "./data";
import { STATUS_LABEL, windowDates, windowTitle } from "./deadlines";
import { durationNotes, RULE_NOT_WINDOW, type Instrument } from "./legalNotes";
import { ObservationForm } from "./ObservationForm";
import { MyObservations, Receipt } from "./Receipt";
import { useReceipts, type Receipt as ReceiptData } from "./receipts";
import { WINDOW_STATUS } from "./words";

const observationsText = (n: number) =>
  n === 1 ? "1 observación enviada" : `${String(n)} observaciones enviadas`;

/** The case's participation windows; an open one takes a guided observation and gives a receipt. */
export function Participation({
  caseId,
  windows,
  instrument,
  mode,
}: {
  caseId: number;
  windows: ParticipationWindow[];
  /** The case's instrument, when known: the legal notes then give only its rule. */
  instrument?: Instrument | undefined;
  /** The case's mode: a simulation says that what is sent does not reach the SEA. */
  mode?: string | undefined;
}) {
  const open = windows.filter((w) => w.status === "open" && takesObservations(w.kind));
  // A window that refused an observation keeps its form (and the draft) after the reload shows it
  // closed, so the citizen sees why and does not lose what they wrote.
  const [refused, setRefused] = useState<number | null>(null);
  // The receipt just given, per window: it takes the form's place until "Escribir otra".
  const [given, setGiven] = useState<Record<number, ReceiptData | undefined>>({});
  const { receipts, add } = useReceipts(caseId);
  return (
    <Stack gap={4}>
      {open.length === 0 && (
        <Notice tone="info" title="Ahora no hay un plazo abierto para enviar observaciones">
          <p>Aquí verás cuándo abre la próxima etapa de participación ciudadana.</p>
        </Notice>
      )}
      {open.length > 0 && mode === "simulation" && (
        <Notice tone="info" title="Esto es un ejercicio">
          <p>Lo que envíes en esta simulación no llega al SEA.</p>
        </Notice>
      )}
      {windows.map((w) => {
        const receipt = given[w.id];
        return (
          <WindowCard key={w.id} window={w}>
            {takesObservations(w.kind) && (w.status === "open" || refused === w.id) && (
              <>
                <LegalNote kind={w.kind} instrument={instrument} />
                {receipt === undefined ? (
                  <ObservationForm
                    caseId={caseId}
                    window={w}
                    onRefused={() => {
                      setRefused(w.id);
                    }}
                    onSent={(r) => {
                      add(r);
                      setGiven((all) => ({ ...all, [w.id]: r }));
                    }}
                  />
                ) : (
                  <Receipt
                    receipt={receipt}
                    instrument={instrument}
                    onAnother={() => {
                      setGiven((all) => ({ ...all, [w.id]: undefined }));
                    }}
                  />
                )}
              </>
            )}
          </WindowCard>
        );
      })}
      <MyObservations receipts={receipts} />
    </Stack>
  );
}

/** One window: its kind, dates and status, and what it takes (`children`). */
function WindowCard({ window: w, children }: { window: ParticipationWindow; children: ReactNode }) {
  return (
    <Card
      title={windowTitle(w)}
      description={windowDates(w)}
      actions={
        <Badge tone={WINDOW_STATUS[w.status].tone} dot={w.status === "open" ? "pulse" : false}>
          {STATUS_LABEL[w.status]}
        </Badge>
      }
    >
      <Stack gap={3}>
        <Text tone="muted" size="sm">
          {observationsText(w.observations)}
        </Text>
        {w.status === "open" && !takesObservations(w.kind) && (
          <Text tone="muted" size="sm">
            Este proceso es con comunidades indígenas, por medio de sus instituciones: no recibe
            observaciones del público.
          </Text>
        )}
        {children}
      </Stack>
    </Card>
  );
}

/** How long the law gives this kind of window, said as the law's rule, not this window's length. */
function LegalNote({ kind, instrument }: { kind: string; instrument: Instrument | undefined }) {
  const title = useId();
  const notes = durationNotes(kind, instrument);
  if (notes.length === 0) return null;
  return (
    <aside role="note" aria-labelledby={title}>
      <Stack gap={1}>
        <Text size="sm" id={title}>
          <strong>Lo que dice la ley</strong>
        </Text>
        {notes.map((note) => (
          <Text key={note} size="sm" tone="muted">
            {note}
          </Text>
        ))}
        <Text size="sm" tone="muted">
          {RULE_NOT_WINDOW}
        </Text>
      </Stack>
    </aside>
  );
}
