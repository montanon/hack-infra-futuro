// The foot of "Nuevo ingreso" (HIF-246): "Presentar al SEA", what still stands in the way, and
// the confirmation once filed. Filing is simulated; the line under the confirmation says so.
import { Button, Notice } from "@hif/web/ui";

interface IngresoSubmitProps {
  sent: boolean;
  /** What is still missing, in words; empty when the titular can file. */
  missing: string[];
  onFile: () => void;
}

export function IngresoSubmit({ sent, missing, onFile }: IngresoSubmitProps) {
  return (
    <section className="hif-ingreso__submit" aria-label="Presentar">
      {sent ? (
        <Notice tone="success" title="Ingreso enviado con tu autorrevisión adjunta.">
          <p>El SEA lo recibirá junto a la guía del agente.</p>
          <p className="hif-ingreso__muted">Simulación: no se presenta en e-SEIA.</p>
        </Notice>
      ) : (
        <>
          <Button variant="primary" size="lg" disabled={missing.length > 0} onClick={onFile}>
            Presentar al SEA
          </Button>
          {missing.length > 0 && (
            <ul className="hif-ingreso__missing" aria-label="Lo que falta">
              {missing.map((m) => (
                <li key={m}>{m}</li>
              ))}
            </ul>
          )}
        </>
      )}
    </section>
  );
}
