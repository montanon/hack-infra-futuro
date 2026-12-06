import { useId, type KeyboardEvent, type ReactNode } from "react";

interface PanelProps {
  title: ReactNode;
  /** Shows a close button and closes on Escape. Omit for a panel that stays. */
  onClose?: () => void;
  /** Below the body, pinned: the panel's actions. */
  footer?: ReactNode;
  children: ReactNode;
}

/** A side panel beside the screen: the selected record, filters, details. */
export function Panel({ title, onClose, footer, children }: PanelProps) {
  const titleId = useId();
  const onKeyDown = (event: KeyboardEvent) => {
    if (event.key === "Escape" && onClose) onClose();
  };
  return (
    <aside className="hif-panel" aria-labelledby={titleId} onKeyDown={onKeyDown}>
      <div className="hif-panel__header">
        <h2 id={titleId} className="hif-panel__title">
          {title}
        </h2>
        {onClose && (
          <button type="button" className="hif-panel__close" aria-label="Cerrar" onClick={onClose}>
            <span aria-hidden="true">×</span>
          </button>
        )}
      </div>
      <div className="hif-panel__body">{children}</div>
      {footer !== undefined && <div className="hif-panel__footer">{footer}</div>}
    </aside>
  );
}
