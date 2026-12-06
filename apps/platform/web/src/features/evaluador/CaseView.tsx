import { QueryView } from "@hif/web/query";
import { Badge, Card, Grid, Stack, Stat } from "@hif/web/ui";

import { CaseMoves } from "./CaseMoves";
import { CaseTimeline } from "./CaseTimeline";
import { useCase } from "./data";
import { stateLabel } from "./labels";
import type { EvaluatorActor } from "./role";

interface Props {
  caseId: number;
  actor: EvaluatorActor;
}

/** One case: where it is, what I may do now and with which article, and what happened. */
export function CaseView({ caseId, actor }: Props) {
  const query = useCase(caseId, actor);
  return (
    <QueryView query={query} errorTitle={`No se pudo cargar el caso ${String(caseId)}`}>
      {(c) => (
        <Stack gap={6}>
          <Card
            title={`Caso ${String(c.id)}`}
            actions={
              <Badge tone="brand" dot>
                {stateLabel(c.state)}
              </Badge>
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
