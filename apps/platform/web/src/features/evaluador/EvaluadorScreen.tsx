import { Heading, Stack, Text } from "@hif/web/ui";
import { useState } from "react";

import { CaseView } from "./CaseView";
import { OpenCaseForm } from "./OpenCaseForm";
import { useEvaluatorActor } from "./role";

/**
 * The evaluator's desk: open a case, see where it stands and take the steps the kernel allows, each
 * with its article of law. The queue of cases waiting on me joins it once `GET /api/cases?actor=`
 * exists (HIF-139); until then a case opens by its number.
 */
export function EvaluadorScreen() {
  const actor = useEvaluatorActor();
  const [open, setOpen] = useState<number | null>(null);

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
      {open !== null && <CaseView key={open} caseId={open} actor={actor} />}
    </Stack>
  );
}
