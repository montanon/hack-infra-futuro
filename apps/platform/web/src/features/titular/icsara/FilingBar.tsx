import { Badge, Button, Notice, Text } from "@hif/web/ui";
import { useState } from "react";

import { newFilingKey, type Case, type useFileAdenda } from "../data";
import { stateLabel } from "../labels";
import { PdfPicker } from "../PdfPicker";

type Mutation = ReturnType<typeof useFileAdenda>;

interface Props {
  current: Case;
  /** The ICSARA's number, 1 for the first round. */
  round: number;
  mutation: Mutation;
  /** The Adenda answering this round is filed already. */
  filed: boolean;
  /** Observations still without an answer. */
  pending: number;
}

/**
 * Why the Adenda cannot be filed now, or null when it can. The kernel's `file_adenda` has no
 * guard; the PDF is this platform's own requirement (correction i), so it says so.
 */
function blocker(filed: boolean, allowed: boolean, file: File | null): string | null {
  if (filed) return "Ya presentaste la Adenda de este ICSARA.";
  if (!allowed) return "El estado actual del caso no permite presentar la Adenda.";
  if (file === null) return "Adjunta el PDF de la Adenda: lo pedimos para presentarla.";
  return null;
}

/** The bar fixed under the workspace: attach the Adenda's PDF and file it. */
export function FilingBar({ current, round, mutation, filed, pending }: Props) {
  const [file, setFile] = useState<File | null>(null);
  const [key, setKey] = useState(newFilingKey);
  const filing = current.enabled.find(
    (m) => m.event === "file_adenda" && m.missing_guards.length === 0
  );
  const reason = blocker(filed, filing !== undefined, file);

  const submit = () => {
    if (file === null) return;
    mutation.mutate(
      { file, key },
      {
        onSuccess: (outcome) => {
          if (outcome.ok) {
            // The answers stay: they are the record of what the Adenda answered.
            setFile(null);
            setKey(newFilingKey());
          }
        },
      }
    );
  };

  return (
    <div className="icsara__bar" role="region" aria-label="Presentar la Adenda">
      <FilingResult mutation={mutation} />
      <div className="icsara__bar-row">
        {!filed && <PdfPicker label="PDF de la Adenda" file={file} onChange={setFile} />}
        <div className="icsara__bar-action">
          <Button
            variant="primary"
            disabled={reason !== null}
            loading={mutation.isPending}
            onClick={submit}
          >
            Presentar la Adenda
          </Button>
          {filing && <Badge tone="brand">{filing.legal_source}</Badge>}
        </div>
      </div>
      {reason === null ? (
        pending > 0 && (
          <Text tone="muted" size="sm">
            Quedan {pending} observaciones sin respuesta del ICSARA N° {round}. Puedes presentar
            igual: quedarán sin respuesta en la Adenda.
          </Text>
        )
      ) : (
        <Text tone="muted" size="sm">
          {reason}
        </Text>
      )}
    </div>
  );
}

function FilingResult({ mutation }: { mutation: Mutation }) {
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
    const source = outcome.rejected.legal_source;
    return (
      <Notice tone="danger" title="No se pudo presentar la Adenda">
        <p>
          El procedimiento no permite este paso: {outcome.rejected.reason}.
          {source && ` Fuente: ${source}.`}
        </p>
      </Notice>
    );
  }
  return (
    <Notice tone="success" title="Adenda presentada">
      <p>
        El caso pasó a: {stateLabel(outcome.case.state)}. Tus respuestas siguen guardadas en este
        navegador.
      </p>
    </Notice>
  );
}
