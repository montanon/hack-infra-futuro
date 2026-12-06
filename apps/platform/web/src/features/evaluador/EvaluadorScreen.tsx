import { QueryView } from "@hif/web/query";
import { Heading, Skeleton, Stack, Text } from "@hif/web/ui";
import { type ReactNode, useState } from "react";

import { caseInAddress } from "./address";
import { CaseQueue } from "./CaseQueue";
import { CaseView } from "./CaseView";
import { useQueue } from "./data";
import { OpenCaseForm } from "./OpenCaseForm";
import { useEvaluatorActor } from "./role";

/**
 * The evaluator's desk: the cases waiting on me (`GET /api/cases?actor=`), or any case by its
 * number; open one to see where it stands and take the steps the kernel allows, each with its
 * article of law.
 */
interface Props {
  /** Controls for the open case that other features own (the app passes a follow button). */
  caseActions?: (caseId: number) => ReactNode;
}

export function EvaluadorScreen({ caseActions }: Props = {}) {
  const actor = useEvaluatorActor();
  // The case a link opened: `?caso=<n>` (a notice's link lands here).
  const [open, setOpen] = useState<number | null>(caseInAddress);
  const queue = useQueue(actor);

  return (
    <Stack gap={6}>
      <Stack gap={2}>
        <Heading level={1}>Evaluación</Heading>
        <Text tone="muted">
          Cada paso que tomas pasa por el kernel del SEIA: solo verás los que la ley te permite en
          esta etapa, con el artículo que los respalda.
        </Text>
      </Stack>
      <QueryView
        query={queue}
        loading={<Skeleton label="Cargando casos" />}
        errorTitle="No se pudo cargar la lista de casos"
      >
        {(cases) => <CaseQueue cases={cases} onOpen={setOpen} />}
      </QueryView>
      <Stack gap={2}>
        <Heading level={2}>Abrir por número</Heading>
        <OpenCaseForm onOpen={setOpen} />
      </Stack>
      {open !== null && (
        <CaseView key={open} caseId={open} actor={actor} actions={caseActions?.(open)} />
      )}
    </Stack>
  );
}
