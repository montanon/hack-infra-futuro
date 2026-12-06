import { QueryView } from "@hif/web/query";
import { EmptyState } from "@hif/web/ui";

import { useIcsaras, type Case } from "../data";
import "../icsara.css";
import { LoadFailed, NotLoaded } from "./NotLoaded";
import { issuedRounds, pickRound } from "./rounds";
import { Workspace } from "./Workspace";

interface Props {
  /** The case as the titular sees it: its state, history and enabled moves. */
  current: Case;
  /** The expediente on e-SEIA, where the ICSARA's official text is. */
  expedienteUrl?: string | null;
}

/**
 * The ICSARA tab: answer the observations of the round the SEA issued in this case, then file
 * the Adenda. Shown only once the case has an `issue_icsara` step (correction h: a simulation
 * lists its project's real ICSARAs from the start).
 */
export function IcsaraWorkspace({ current, expedienteUrl = null }: Props) {
  const round = issuedRounds(current);
  if (round === 0) {
    return (
      <EmptyState
        title="El SEA aún no emite un ICSARA en este caso"
        description="Cuando lo emita, sus observaciones aparecerán aquí para que las respondas."
      />
    );
  }
  return <Rounds current={current} round={round} expedienteUrl={expedienteUrl} />;
}

function Rounds({
  current,
  round,
  expedienteUrl,
}: {
  current: Case;
  round: number;
  expedienteUrl: string | null;
}) {
  const icsaras = useIcsaras(current.id);
  if (icsaras.isError) {
    // A failed load is no reason to lose the Adenda: the retry and the filing stay.
    return <LoadFailed current={current} expedienteUrl={expedienteUrl} query={icsaras} />;
  }
  return (
    <QueryView
      query={icsaras}
      // With no observations loaded the Adenda is still filed from here (gap B).
      isEmpty={(list) => (pickRound(list, round)?.observations.length ?? 0) === 0}
      empty={<NotLoaded current={current} expedienteUrl={expedienteUrl} />}
      errorTitle="No se pudo cargar el ICSARA"
    >
      {(list) => {
        const icsara = pickRound(list, round);
        return (
          icsara && (
            // One workspace per ICSARA: a new round starts with its own answers.
            <Workspace
              key={icsara.id}
              current={current}
              icsara={icsara}
              expedienteUrl={expedienteUrl}
            />
          )
        );
      }}
    </QueryView>
  );
}
