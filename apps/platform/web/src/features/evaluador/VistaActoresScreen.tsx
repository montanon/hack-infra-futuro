import { Grid, Heading, Stack, Text } from "@hif/web/ui";
import { useState } from "react";

import { caseInAddress, putCaseInAddress } from "./address";
import { CaseView } from "./CaseView";
import type { CaseActor } from "./data";
import { OpenCaseForm } from "./OpenCaseForm";

/** The three parties, in the order a case reaches them on the screen. */
const COLUMNS: readonly { actor: CaseActor; label: string }[] = [
  { actor: "citizen", label: "Vecino" },
  { actor: "sea", label: "Evaluador (SEA)" },
  { actor: "titular", label: "Titular" },
];

/**
 * One case as each party sees it, side by side: its stage, the moves the kernel allows that party
 * now, with their legal source, and its history. A step in one column refreshes all three.
 */
export function VistaActoresScreen() {
  const [open, setOpen] = useState<number | null>(caseInAddress);
  const show = (caseId: number) => {
    putCaseInAddress(caseId);
    setOpen(caseId);
  };

  return (
    <Stack gap={6}>
      <Stack gap={2}>
        <Heading level={1}>Vista por actor</Heading>
        <Text tone="muted">
          El mismo caso como lo ven el vecino, el evaluador y el titular. Un paso en una columna
          actualiza las tres: es un solo proceso, verificado por el kernel del SEIA.
        </Text>
      </Stack>
      <OpenCaseForm onOpen={show} initial={open} />
      {open !== null && (
        <Grid min="var(--size-grid-min)">
          {COLUMNS.map(({ actor, label }) => (
            <section key={`${String(open)}-${actor}`} aria-label={label}>
              <Stack gap={4}>
                <Heading level={2}>{label}</Heading>
                <CaseView caseId={open} actor={actor} />
              </Stack>
            </section>
          ))}
        </Grid>
      )}
    </Stack>
  );
}
