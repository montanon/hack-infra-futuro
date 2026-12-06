import { QueryView } from "@hif/web/query";
import { Notice, Stack } from "@hif/web/ui";
import type { ReactNode } from "react";

import { useFileAdenda, type Case, type useIcsaras } from "../data";
import { FilingBar } from "./FilingBar";
import { OfficialText } from "./ObservationList";
import { issuedRounds, latestRoundFiled } from "./rounds";

export const NOT_LOADED = "El SEA emitió el ICSARA; sus observaciones no están cargadas.";

interface Props {
  current: Case;
  expedienteUrl?: string | null;
  /** What to say instead of "not loaded", e.g. the failed load with its retry. */
  notice?: ReactNode;
}

/**
 * Gap B: the SEA issued the ICSARA but this deployment has none of its observations, or could not
 * load them. The Adenda can still be filed, with its PDF, answering the ICSARA as the expediente
 * publishes it.
 */
export function NotLoaded({ current, expedienteUrl = null, notice }: Props) {
  const fileAdenda = useFileAdenda(current.id);
  const filed = fileAdenda.data?.ok === true || latestRoundFiled(current);
  return (
    <Stack gap={4}>
      {notice ?? (
        <Notice tone="info" title={NOT_LOADED}>
          <OfficialText url={expedienteUrl} />
        </Notice>
      )}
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

/** The ICSARA failed to load: the error with its retry, and the Adenda still filed below it. */
export function LoadFailed({
  query,
  ...rest
}: Omit<Props, "notice"> & { query: ReturnType<typeof useIcsaras> }) {
  return (
    <NotLoaded
      {...rest}
      notice={
        <QueryView query={query} errorTitle="No se pudo cargar el ICSARA">
          {() => null}
        </QueryView>
      }
    />
  );
}
