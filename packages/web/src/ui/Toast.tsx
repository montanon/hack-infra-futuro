import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";

import { ToastContext, type ToastInput } from "./toastContext";

interface ToastProviderProps {
  children: ReactNode;
  /** How long a toast stays, in milliseconds. */
  duration?: number;
}

interface Shown extends ToastInput {
  id: number;
}

const TONE = { success: "success", error: "danger", info: "info" } as const;

/**
 * Holds the toasts of an app and the live region that announces them. Wrap the app once;
 * screens call `useToast()`. Errors are alerts; the rest are polite status messages.
 */
export function ToastProvider({ children, duration = 6000 }: ToastProviderProps) {
  const [toasts, setToasts] = useState<Shown[]>([]);
  const next = useRef(0);
  const timers = useRef(new Map<number, ReturnType<typeof setTimeout>>());

  const dismiss = useCallback((id: number) => {
    clearTimeout(timers.current.get(id));
    timers.current.delete(id);
    setToasts((list) => list.filter((toast) => toast.id !== id));
  }, []);

  const show = useCallback(
    (toast: ToastInput) => {
      next.current += 1;
      const id = next.current;
      setToasts((list) => [...list, { ...toast, id }]);
      timers.current.set(
        id,
        setTimeout(() => {
          dismiss(id);
        }, duration)
      );
    },
    [dismiss, duration]
  );

  useEffect(() => {
    const pending = timers.current;
    return () => {
      for (const timer of pending.values()) clearTimeout(timer);
    };
  }, []);

  return (
    <ToastContext value={show}>
      {children}
      <div className="hif-toasts" role="region" aria-label="Notificaciones" aria-live="polite">
        {toasts.map((toast) => (
          <div
            key={toast.id}
            className="hif-toast"
            data-tone={TONE[toast.tone]}
            role={toast.tone === "error" ? "alert" : "status"}
          >
            <div className="hif-toast__text">
              <p className="hif-toast__title">{toast.title}</p>
              {toast.body !== undefined && <p className="hif-toast__body">{toast.body}</p>}
            </div>
            <button
              type="button"
              className="hif-toast__close"
              aria-label="Cerrar aviso"
              onClick={() => {
                dismiss(toast.id);
              }}
            >
              ×
            </button>
          </div>
        ))}
      </div>
    </ToastContext>
  );
}
