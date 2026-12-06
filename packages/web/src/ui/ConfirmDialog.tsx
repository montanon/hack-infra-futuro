import { useEffect, useId, useRef, type KeyboardEvent, type ReactNode } from "react";

import { Button } from "./Button";

interface ConfirmDialogProps {
  open: boolean;
  title: ReactNode;
  /** What will happen: the resulting stage, the legal source. */
  children?: ReactNode;
  confirmLabel?: string;
  cancelLabel?: string;
  /** `danger` paints the confirm red and starts focus on Cancelar. */
  tone?: "default" | "danger";
  /** The action is running: the confirm spins and the dialog cannot be dismissed. */
  pending?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}

const FOCUSABLE =
  'button:not(:disabled), [href], input:not(:disabled), select, textarea, [tabindex]:not([tabindex="-1"])';

/**
 * Asks before an action. A modal dialog: focus moves in, Tab stays inside, Escape cancels and
 * focus goes back to whatever opened it.
 */
export function ConfirmDialog({
  open,
  title,
  children,
  confirmLabel = "Confirmar",
  cancelLabel = "Cancelar",
  tone = "default",
  pending = false,
  onConfirm,
  onCancel,
}: ConfirmDialogProps) {
  const id = useId();
  const dialog = useRef<HTMLDivElement>(null);
  const confirm = useRef<HTMLButtonElement>(null);
  const cancel = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!open) return;
    const opener = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    (tone === "danger" ? cancel : confirm).current?.focus();
    return () => {
      opener?.focus();
    };
  }, [open, tone]);

  if (!open) return null;

  const onKeyDown = (event: KeyboardEvent) => {
    if (event.key === "Escape") {
      event.preventDefault();
      if (!pending) onCancel();
      return;
    }
    if (event.key !== "Tab" || dialog.current === null) return;
    const items = [...dialog.current.querySelectorAll<HTMLElement>(FOCUSABLE)];
    if (items.length === 0) return;
    const at = items.indexOf(document.activeElement as HTMLElement);
    const next = event.shiftKey
      ? (at <= 0 ? items.length : at) - 1
      : at === items.length - 1
        ? 0
        : at + 1;
    event.preventDefault();
    items[next]?.focus();
  };

  return (
    <div className="hif-dialog__backdrop">
      <div
        ref={dialog}
        className="hif-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby={`${id}-title`}
        aria-describedby={children === undefined ? undefined : `${id}-body`}
        data-tone={tone}
        onKeyDown={onKeyDown}
      >
        <h2 className="hif-dialog__title" id={`${id}-title`}>
          {title}
        </h2>
        {children !== undefined && (
          <div className="hif-dialog__body" id={`${id}-body`}>
            {children}
          </div>
        )}
        <div className="hif-dialog__actions">
          <Button ref={cancel} variant="ghost" disabled={pending} onClick={onCancel}>
            {cancelLabel}
          </Button>
          <Button
            ref={confirm}
            variant={tone === "danger" ? "danger" : "primary"}
            loading={pending}
            onClick={onConfirm}
          >
            {confirmLabel}
          </Button>
        </div>
      </div>
    </div>
  );
}
