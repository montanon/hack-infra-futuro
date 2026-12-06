import { Button, Heading, Stack, Text, TextInput } from "@hif/web/ui";
import { type ReactNode, useState, type SyntheticEvent } from "react";

import { CaseView } from "./CaseView";
import { useEvaluatorActor } from "./role";

/** A positive whole number, or null. */
function caseNumber(raw: string): number | null {
  const digits = raw.trim();
  if (!/^\d+$/.test(digits)) return null;
  const n = Number(digits);
  return n > 0 ? n : null;
}

/**
 * The evaluator's desk: open a case, see where it stands and take the steps the kernel allows, each
 * with its article of law. The queue of cases waiting on me joins it once `GET /api/cases?actor=`
 * exists (HIF-139); until then a case opens by its number.
 */
interface Props {
  /** Controls for the open case that other features own (the app passes a follow button). */
  caseActions?: (caseId: number) => ReactNode;
}

/** The case a link opened: `?caso=<n>` (a notice's link lands here). */
function linkedCase(): number | null {
  return caseNumber(new URLSearchParams(window.location.search).get("caso") ?? "");
}

export function EvaluadorScreen({ caseActions }: Props = {}) {
  const actor = useEvaluatorActor();
  const [draft, setDraft] = useState("");
  const [invalid, setInvalid] = useState(false);
  const [open, setOpen] = useState<number | null>(linkedCase);

  const submit = (event: SyntheticEvent) => {
    event.preventDefault();
    const n = caseNumber(draft);
    setInvalid(n === null);
    if (n !== null) setOpen(n);
  };

  return (
    <Stack gap={6}>
      <Stack gap={2}>
        <Heading level={1}>Evaluación</Heading>
        <Text tone="muted">
          Cada paso que tomas pasa por el kernel del SEIA: solo verás los que la ley te permite en
          esta etapa, con el artículo que los respalda.
        </Text>
      </Stack>
      <form onSubmit={submit} aria-label="Abrir un caso">
        <Stack direction="row" gap={3} align="end">
          <TextInput
            label="Número de caso"
            inputMode="numeric"
            value={draft}
            onChange={(e) => {
              setDraft(e.target.value);
            }}
            error={invalid ? "Escribe un número de caso válido." : undefined}
          />
          <Button type="submit" variant="primary">
            Abrir
          </Button>
        </Stack>
      </form>
      {open !== null && (
        <CaseView key={open} caseId={open} actor={actor} actions={caseActions?.(open)} />
      )}
    </Stack>
  );
}
