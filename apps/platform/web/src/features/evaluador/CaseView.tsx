import { QueryView } from "@hif/web/query";
import { Badge, Card, Grid, Stack, Stat } from "@hif/web/ui";
import type { ReactNode } from "react";

import { CaseMoves } from "./CaseMoves";
import { CaseTimeline } from "./CaseTimeline";
import { isSimulation, useCase, type CaseActor } from "./data";
import { stateLabel } from "./labels";

interface Props {
  caseId: number;
  actor: CaseActor;
  /** Extra controls beside the state badge, e.g. following the case (the app passes them). */
  actions?: ReactNode;
}

/** One case: where it is, what I may do now and with which article, and what happened. */
export function CaseView({ caseId, actor, actions }: Props) {
  const query = useCase(caseId, actor);
  return (
    <QueryView query={query} errorTitle={`No se pudo cargar el caso ${String(caseId)}`}>
      {(c) => (
        <Stack gap={6}>
          <Card
            title={`Caso ${String(c.id)}`}
            actions={
              <Stack direction="row" gap={2}>
                {isSimulation(c) && <Badge tone="warning">simulación</Badge>}
                {actions}
                <Badge tone="brand" dot>
                  {stateLabel(c.state)}
                </Badge>
              </Stack>
            }
          >
            <Grid>
              <Stat label="Etapa actual" value={stateLabel(c.state)} />
              <Stat label="Pasos registrados" value={String(c.history.length)} />
              <Stat label="Antecedentes acreditados" value={String(c.facts.length)} />
            </Grid>
          </Card>
          <CaseMoves caseId={c.id} actor={actor} moves={c.enabled} />
          <CaseTimeline entries={c.history} />
        </Stack>
      )}
    </QueryView>
  );
}
