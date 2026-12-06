import type { ExpedienteFicha } from "./data";
import { useRetryExpedienteFetch } from "./data";

type Fetch = NonNullable<ExpedienteFicha["fetch"]>;

const WAITING = "Trayendo el expediente desde el e-SEIA…";
const UNAVAILABLE = "No pudimos traer el expediente desde el e-SEIA en este momento.";

interface Props {
  seiaId: number;
  fetch: Fetch;
  /** Only a signed-in caller may queue the fetch again (the API answers 401 otherwise). */
  canRetry: boolean;
}

function Running({ fetch }: { fetch: Fetch }) {
  const total = fetch.documents_total;
  if (total === null) return <p role="status">{WAITING}</p>;
  const percent = total > 0 ? Math.min(100, (fetch.documents_done / total) * 100) : 0;
  return (
    <div>
      <p role="status">
        Descargando expediente: {fetch.documents_done} de {total} documentos
      </p>
      <div
        role="progressbar"
        aria-label="Descarga del expediente"
        aria-valuemin={0}
        aria-valuemax={total}
        aria-valuenow={fetch.documents_done}
        style={{
          height: "var(--space-2)",
          background: "var(--color-border)",
          borderRadius: "var(--radius-full)",
        }}
      >
        <div
          style={{
            height: "100%",
            width: `${String(percent)}%`,
            background: "var(--color-brand)",
          }}
        />
      </div>
    </div>
  );
}

/** The on-demand e-SEIA fetch of an expediente (HIF-228): progress, or a failure with retry. */
export function FetchProgress({ seiaId, fetch, canRetry }: Props) {
  const retry = useRetryExpedienteFetch(seiaId);

  if (fetch.status === "pending") return <p role="status">{WAITING}</p>;
  if (fetch.status === "running") return <Running fetch={fetch} />;
  if (fetch.status === "stalled") {
    return (
      <div role="alert">
        <p>{UNAVAILABLE}</p>
      </div>
    );
  }
  if (fetch.status === "failed" || fetch.status === "blocked") {
    return (
      <div role="alert">
        {fetch.status === "failed" ? (
          <>
            <p>{UNAVAILABLE}</p>
            {fetch.error !== null ? <p className="project-ficha-scope">{fetch.error}</p> : null}
          </>
        ) : (
          <p>El e-SEIA pidió una verificación; lo intentaremos más tarde.</p>
        )}
        {canRetry ? (
          <button
            type="button"
            disabled={retry.isPending}
            onClick={() => {
              retry.mutate();
            }}
          >
            Reintentar
          </button>
        ) : (
          <p className="project-ficha-scope">Inicia sesión para pedirlo de nuevo.</p>
        )}
      </div>
    );
  }
  return null;
}
