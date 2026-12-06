import { QueryView } from "@hif/web/query";
import { Badge, Button, Card, EmptyState, Notice, Stack, Text, TextArea } from "@hif/web/ui";
import { useState } from "react";

import { PdfPicker } from "./PdfPicker";
import { newFilingKey, useFileAdenda, useIcsaras, type Case, type Icsara } from "./data";
import { answeredCount, useAnswersDraft } from "./draft";
import { stateLabel } from "./labels";

type Move = Case["enabled"][number];
type Observation = Icsara["observations"][number];

interface Props {
  caseId: number;
  /** The kernel's `file_adenda` move for the titular, when the case's state allows it now. */
  filing: Move | undefined;
}

/** Answer the case's latest ICSARA: one answer per observation, then file the Adenda. */
export function IcsaraAnswer({ caseId, filing }: Props) {
  const icsaras = useIcsaras(caseId);
  return (
    <QueryView
      query={icsaras}
      isEmpty={(list) => list.length === 0}
      empty={
        <EmptyState
          title="Tu caso aún no tiene un ICSARA"
          description="Cuando el SEA emita uno, sus observaciones aparecerán aquí para responderlas."
        />
      }
      errorTitle="No se pudo cargar el ICSARA"
    >
      {(list) => {
        // The newest round with observations: a newer round may be issued before its
        // observations are loaded (the Kimal simulation's round 2).
        const round = list.find((i) => i.observations.length > 0) ?? list[0];
        return (
          round && (
            // One form per round: a new ICSARA starts fresh, not "filed" from the last one.
            <AdendaForm key={round.id} caseId={caseId} icsara={round} filing={filing} />
          )
        );
      }}
    </QueryView>
  );
}

const day = (iso: string) =>
  new Date(`${iso}T12:00:00`).toLocaleDateString("es-CL", {
    day: "numeric",
    month: "long",
    year: "numeric",
  });

function observationLabel(o: Observation) {
  const chapter = o.chapter_title ? `${o.chapter_no}. ${o.chapter_title}` : o.chapter_no;
  return `Observación ${o.number} · Capítulo ${chapter} (${o.obs_key})`;
}

/** Why the Adenda cannot be filed yet, or null when it can. */
function filingBlocker(filing: Move | undefined, file: File | null): string | null {
  if (filing === undefined) return "El estado actual del caso no permite presentar una Adenda.";
  if (file === null) return "Adjunta el PDF de la Adenda.";
  return null;
}

function AdendaForm({
  caseId,
  icsara,
  filing,
}: {
  caseId: number;
  icsara: Icsara;
  filing: Move | undefined;
}) {
  const { answers, setAnswer, clear } = useAnswersDraft(caseId, icsara.id);
  const [file, setFile] = useState<File | null>(null);
  const [key, setKey] = useState(newFilingKey);
  const fileAdenda = useFileAdenda(caseId);
  const ids = icsara.observations.map((o) => o.id);
  const answered = answeredCount(answers, ids);
  const pending = ids.length - answered;
  // Once filed, the case has moved on: no reason why it cannot be filed (it just was).
  const filed = fileAdenda.data?.ok === true;
  const blocker = filed ? null : filingBlocker(filing, file);
  const canFile = !filed && blocker === null;

  const submit = () => {
    if (file === null) return;
    fileAdenda.mutate(
      { file, key },
      {
        onSuccess: (outcome) => {
          if (outcome.ok) {
            clear();
            setFile(null);
            setKey(newFilingKey());
          }
        },
      }
    );
  };

  return (
    <Stack gap={6}>
      <Stack gap={2}>
        <Stack direction="row" gap={2} align="center">
          <Text size="lg">ICSARA N° {icsara.sequence}</Text>
          {filing && <Badge tone="brand">{filing.legal_source}</Badge>}
        </Stack>
        {icsara.answer_due_on && (
          <Text tone="muted">Plazo para responder: {day(icsara.answer_due_on)}</Text>
        )}
        <Text tone="muted" aria-live="polite">
          Respondiste {answered} de {ids.length} observaciones. Tus respuestas se guardan como
          borrador en este navegador.
        </Text>
      </Stack>
      <PdfPicker label="PDF de la Adenda" file={file} onChange={setFile} />
      <FilingResult mutation={fileAdenda} />
      <Stack direction="row" gap={3} align="center">
        <Button
          variant="primary"
          disabled={!canFile}
          loading={fileAdenda.isPending}
          onClick={submit}
        >
          Presentar Adenda
        </Button>
        {blocker !== null && <Text tone="muted">{blocker}</Text>}
      </Stack>
      {canFile && pending > 0 && (
        <Notice tone="warning" title={`Quedan ${String(pending)} observaciones sin respuesta`}>
          <p>Puedes presentar igual: las que no respondas quedarán pendientes en la Adenda.</p>
        </Notice>
      )}
      {ids.length === 0 ? (
        <EmptyState title="Este ICSARA no tiene observaciones cargadas" />
      ) : (
        <ol className="titular-list" aria-label="Observaciones del ICSARA">
          {icsara.observations.map((o) => (
            <li key={o.id}>
              <Card>
                <TextArea
                  label={observationLabel(o)}
                  hint={o.text ?? undefined}
                  value={answers[String(o.id)] ?? ""}
                  onChange={(event) => {
                    setAnswer(o.id, event.target.value);
                  }}
                />
              </Card>
            </li>
          ))}
        </ol>
      )}
    </Stack>
  );
}

function FilingResult({ mutation }: { mutation: ReturnType<typeof useFileAdenda> }) {
  if (mutation.status === "error") {
    return (
      <Notice tone="danger" title="No se pudo presentar la Adenda">
        <p>{mutation.error.message} Puedes reintentar: no se presentará dos veces.</p>
      </Notice>
    );
  }
  if (mutation.status !== "success") return null;
  const outcome = mutation.data;
  if (!outcome.ok) {
    return (
      <Notice tone="danger" title="El procedimiento no permite este paso">
        <p>{outcome.rejected.reason}</p>
        {outcome.rejected.legal_source && <p>Fuente: {outcome.rejected.legal_source}</p>}
      </Notice>
    );
  }
  return (
    <Notice tone="success" title="Adenda presentada">
      <p>El caso pasó a: {stateLabel(outcome.case.state)}.</p>
    </Notice>
  );
}
