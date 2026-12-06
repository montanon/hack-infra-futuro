import { QueryView } from "@hif/web/query";
import { EmptyState } from "@hif/web/ui";

import { useIcsaras, type Case } from "../data";
import "../icsara.css";
import { issuedRounds, pickRound } from "./rounds";
import { Workspace } from "./Workspace";

interface Props {
  /** The case as the titular sees it: its state, history and enabled moves. */
  current: Case;
}

/**
 * The ICSARA tab: answer the observations of the round the SEA issued in this case, then file
 * the Adenda. Shown only once the case has an `issue_icsara` step (correction h: a simulation
 * lists its project's real ICSARAs from the start).
 */
export function IcsaraWorkspace({ current }: Props) {
  const round = issuedRounds(current);
  if (round === 0) {
    return (
      <EmptyState
        title="El SEA aún no emite un ICSARA en este caso"
        description="Cuando lo emita, sus observaciones aparecerán aquí para que las respondas."
      />
    );
  }
  return <Rounds current={current} round={round} />;
}

function Rounds({ current, round }: { current: Case; round: number }) {
  const icsaras = useIcsaras(current.id);
  return (
    <QueryView
      query={icsaras}
      isEmpty={(list) => pickRound(list, round) === undefined}
      empty={
        <EmptyState
          title="Las observaciones de este ICSARA no están cargadas"
          description="El SEA lo emitió, pero este despliegue aún no tiene su texto."
        />
      }
      errorTitle="No se pudo cargar el ICSARA"
    >
      {(list) => {
        const icsara = pickRound(list, round);
        return (
          icsara && (
            // One workspace per ICSARA: a new round starts with its own answers.
            <Workspace key={icsara.id} current={current} icsara={icsara} />
          )
        );
      }}
    </QueryView>
  );
}
