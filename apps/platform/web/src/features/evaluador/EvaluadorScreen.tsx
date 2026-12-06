import { Heading, Stack, Text } from "@hif/web/ui";
import { type ReactNode, useState } from "react";

import { caseNumber } from "./address";
import { CaseView } from "./CaseView";
import { OpenCaseForm } from "./OpenCaseForm";
import { useEvaluatorActor } from "./role";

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
  const [open, setOpen] = useState<number | null>(linkedCase);

  return (
    <Stack gap={6}>
      <Stack gap={2}>
        <Heading level={1}>Evaluación</Heading>
        <Text tone="muted">
          Cada paso que tomas pasa por el kernel del SEIA: solo verás los que la ley te permite en
          esta etapa, con el artículo que los respalda.
        </Text>
      </Stack>
      <OpenCaseForm onOpen={setOpen} />
      {open !== null && (
        <CaseView key={open} caseId={open} actor={actor} actions={caseActions?.(open)} />
      )}
    </Stack>
  );
}
