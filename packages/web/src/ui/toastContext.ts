import { createContext, useContext, type ReactNode } from "react";

/** What a screen says after an action: Listo or the kernel's refusal. */
export interface ToastInput {
  tone: "success" | "error" | "info";
  title: ReactNode;
  body?: ReactNode;
}

export type ShowToast = (toast: ToastInput) => void;

export const ToastContext = createContext<ShowToast | null>(null);

/** The function that shows a toast. Needs a `ToastProvider` above; without one it throws. */
export function useToast(): ShowToast {
  const show = useContext(ToastContext);
  if (show === null) throw new Error("useToast needs a ToastProvider above it");
  return show;
}
