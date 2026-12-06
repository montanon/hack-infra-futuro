import type { ReactNode } from "react";

import { isShown } from "./cx";

export type StepStatus = "done" | "current" | "upcoming" | "stopped";

/** One stage of an ordered process. `stopped` marks where a process ended early. */
export interface Step {
  id: string;
  label: string;
  status: StepStatus;
  /** When the stage started, already formatted: "20 mar 2023". */
  date?: ReactNode;
  /** A line under the stage: "Participación abierta hasta 17 ene", "Terminó aquí: …". */
  sublabel?: ReactNode;
}

interface StepperProps {
  /** Names the list for screen readers. */
  label: string;
  steps: Step[];
  /** Makes each stage a button (a scrubber); leave out for a read-only ribbon. */
  onSelect?: (id: string) => void;
}

const STATUS_WORDS: Record<StepStatus, string> = {
  done: "completada",
  current: "etapa actual",
  upcoming: "pendiente",
  stopped: "terminó aquí",
};

// The stage the compact line names: where the process is or stopped; when every stage is done
// the last one; otherwise the first not yet reached.
function focusIndex(steps: Step[]): number {
  const here = steps.findIndex((s) => s.status === "current" || s.status === "stopped");
  if (here >= 0) return here;
  const next = steps.findIndex((s) => s.status === "upcoming");
  return next >= 0 ? next : steps.length - 1;
}

function StepBody({ step }: { step: Step }) {
  return (
    <>
      <span className="hif-stepper__mark" aria-hidden="true" />
      <span className="hif-stepper__label">{step.label}</span>
      <span className="hif-sr-only">, {STATUS_WORDS[step.status]}</span>
      {isShown(step.date) && <span className="hif-stepper__date">{step.date}</span>}
      {isShown(step.sublabel) && <span className="hif-stepper__sublabel">{step.sublabel}</span>}
    </>
  );
}

/** Horizontal ordered stages; on narrow screens it shows "Etapa N de M · label" instead. */
export function Stepper({ label, steps, onSelect }: StepperProps) {
  if (steps.length === 0) return null;
  const at = focusIndex(steps);
  const focus = steps[at];
  return (
    <div className="hif-stepper">
      <ol className="hif-stepper__list" aria-label={label}>
        {steps.map((step) => (
          <li
            key={step.id}
            className="hif-stepper__step"
            data-status={step.status}
            aria-current={
              step.status === "current" || step.status === "stopped" ? "step" : undefined
            }
          >
            {onSelect === undefined ? (
              <div className="hif-stepper__body">
                <StepBody step={step} />
              </div>
            ) : (
              <button
                type="button"
                className="hif-stepper__body"
                onClick={() => {
                  onSelect(step.id);
                }}
              >
                <StepBody step={step} />
              </button>
            )}
          </li>
        ))}
      </ol>
      {/* The list above says the same to a screen reader; this line is for narrow screens. */}
      <p className="hif-stepper__compact" aria-hidden="true" data-status={focus?.status}>
        {`Etapa ${String(at + 1)} de ${String(steps.length)} · ${focus?.label ?? ""}`}
      </p>
    </div>
  );
}
