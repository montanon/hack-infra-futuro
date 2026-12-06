import { Button, Card, Heading, Notice, Stack, Text } from "@hif/web/ui";
import { useId } from "react";

import { afterNotes, NOT_A_FILING, type Instrument } from "./legalNotes";
import { sentAt, type Receipt as ReceiptData } from "./receipts";
import { day } from "./words";

/** Proof that an observation was received: its number, when, where, and what comes next. */
export function Receipt({
  receipt,
  instrument,
  onAnother,
}: {
  receipt: ReceiptData;
  instrument?: Instrument | undefined;
  onAnother: () => void;
}) {
  const title = useId();
  return (
    <section aria-labelledby={title}>
      <Notice tone="success" title={<span id={title}>Recibimos tu observación</span>}>
        <Stack gap={3}>
          <Text>
            <strong>Comprobante N.º {String(receipt.id)}</strong>
          </Text>
          <Text size="sm">
            Enviada el {sentAt(receipt.submittedAt)} · {receipt.window}
            {receipt.lastDay !== null && ` · Último día: ${day(receipt.lastDay)}`}
          </Text>
          <Text size="sm">
            Guarda este número: la plataforma no registra quién envió cada observación.
          </Text>
          <Heading level={3} size="md">
            Qué pasa ahora
          </Heading>
          <ul>
            {afterNotes(instrument).map((note) => (
              <li key={note}>
                <Text size="sm">{note}</Text>
              </li>
            ))}
          </ul>
          <Text size="sm" tone="muted">
            {NOT_A_FILING}
          </Text>
          <div>
            <Button variant="secondary" onClick={onAnother}>
              Escribir otra
            </Button>
          </div>
        </Stack>
      </Notice>
    </section>
  );
}

/** The receipts this browser keeps for one case. */
export function MyObservations({ receipts }: { receipts: ReceiptData[] }) {
  const title = useId();
  if (receipts.length === 0) return null;
  return (
    <section aria-labelledby={title}>
      <Card title={<span id={title}>Mis observaciones en este proyecto</span>}>
        <Stack gap={3}>
          <Text size="sm" tone="muted">
            Guardadas solo en este navegador: la plataforma no registra quién envió cada
            observación.
          </Text>
          {receipts.map((r) => (
            <Stack key={r.id} gap={1}>
              <Text>
                <strong>Comprobante N.º {String(r.id)}</strong> · {sentAt(r.submittedAt)}
              </Text>
              <Text size="sm" tone="muted">
                {r.window}
              </Text>
              <Text size="sm">{r.text.length > 200 ? `${r.text.slice(0, 200)}…` : r.text}</Text>
            </Stack>
          ))}
        </Stack>
      </Card>
    </section>
  );
}
