interface SimilaresPromptProps {
  waitingForMap: boolean;
  onConsultar: () => void;
}

/**
 * Persistent map prompt that makes the similares consulta discoverable and keyboard-accessible
 * (HIF-262): shows a visible hint, a real `<button>` to consult the current point, and a live
 * status message while a queued consulta waits for the basemap to finish loading.
 */
export function SimilaresPrompt({ waitingForMap, onConsultar }: SimilaresPromptProps) {
  return (
    <div className="similares-consulta__cta">
      <p className="similares-consulta__cta-hint">
        Doble clic en el mapa o usa el botón para consultar proyectos similares.
      </p>
      <button
        type="button"
        className="similares-consulta__cta-button"
        disabled={waitingForMap}
        aria-busy={waitingForMap}
        onClick={onConsultar}
      >
        Consultar este punto
      </button>
      {waitingForMap ? (
        <p className="similares-consulta__waiting" role="status">
          Cargando mapa… la consulta se abrirá cuando esté listo.
        </p>
      ) : null}
    </div>
  );
}
