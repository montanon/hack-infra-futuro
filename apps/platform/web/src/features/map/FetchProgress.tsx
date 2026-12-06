import type { ExpedienteFicha } from "./data";
import { useRetryExpedienteFetch } from "./data";

type Fetch = NonNullable<ExpedienteFicha["fetch"]>;

const WAITING = "Trayendo el expediente desde el e-SEIA…";

/** The on-demand e-SEIA fetch of an expediente (HIF-228): progress, or a failure with retry. */
export function FetchProgress({ seiaId, fetch }: { seiaId: number; fetch: Fetch }) {
  const retry = useRetryExpedienteFetch(seiaId);

  if (fetch.status === "pending") return <p role="status">{WAITING}</p>;
  if (fetch.status === "running") {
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
  if (fetch.status === "failed" || fetch.status === "blocked") {
    return (
      <div role="alert">
        {fetch.status === "failed" ? (
          <>
            <p>No pudimos traer el expediente desde el e-SEIA.</p>
            {fetch.error !== null ? <p className="project-ficha-scope">{fetch.error}</p> : null}
          </>
        ) : (
          <p>El e-SEIA pidió una verificación; lo intentaremos más tarde.</p>
        )}
        <button
          type="button"
          disabled={retry.isPending}
          onClick={() => {
            retry.mutate();
          }}
        >
          Reintentar
        </button>
      </div>
    );
  }
  return null;
}
