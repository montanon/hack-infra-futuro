import { Notice, Stack } from "@hif/web/ui";

import { useFileAdenda, type Case } from "../data";
import { FilingBar } from "./FilingBar";
import { OfficialText } from "./ObservationList";
import { issuedRounds, latestRoundFiled } from "./rounds";

export const NOT_LOADED = "El SEA emitió el ICSARA; sus observaciones no están cargadas.";

interface Props {
  current: Case;
  expedienteUrl?: string | null;
}

/**
 * Gap B: the SEA issued the ICSARA but this deployment has none of its observations. The Adenda
 * can still be filed, with its PDF, answering the ICSARA as the expediente publishes it.
 */
export function NotLoaded({ current, expedienteUrl = null }: Props) {
  const fileAdenda = useFileAdenda(current.id);
  const filed = fileAdenda.data?.ok === true || latestRoundFiled(current);
  return (
    <Stack gap={4}>
      <Notice tone="info" title={NOT_LOADED}>
        <OfficialText url={expedienteUrl} />
      </Notice>
      {current.mode !== "replay" && (
        <FilingBar
          current={current}
          round={issuedRounds(current)}
          mutation={fileAdenda}
          filed={filed}
          pending={0}
        />
      )}
    </Stack>
  );
}
