// The citizen's receipts, kept in this browser. Observations are anonymous (the API keeps no trace
// of who filed one, and no endpoint reads them back), so this is the only "Mis observaciones".
import { useCallback, useState } from "react";

export interface Receipt {
  /** The API's observation id: the receipt number. */
  id: number;
  caseId: number;
  processId: number;
  /** The window, in words ("Participación ciudadana · ronda 1"). */
  window: string;
  /** The window's last day (`2026-12-20`), when it has one. */
  lastDay: string | null;
  submittedAt: string;
  text: string;
}

const KEY = "hif.vecino.receipts";

const isReceipt = (x: unknown): x is Receipt => {
  if (typeof x !== "object" || x === null) return false;
  const r = x as Record<string, unknown>;
  return (
    typeof r.id === "number" &&
    typeof r.caseId === "number" &&
    typeof r.processId === "number" &&
    typeof r.window === "string" &&
    (typeof r.lastDay === "string" || r.lastDay === null) &&
    typeof r.submittedAt === "string" &&
    typeof r.text === "string"
  );
};

/** Every receipt in this browser; a blocked or corrupt store reads as none. */
export function loadReceipts(): Receipt[] {
  try {
    const raw = window.localStorage.getItem(KEY);
    if (raw === null) return [];
    const parsed: unknown = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed.filter(isReceipt) : [];
  } catch {
    return [];
  }
}

/** Add a receipt (a resend of the same observation replaces it); returns the whole list. */
export function saveReceipt(receipt: Receipt): Receipt[] {
  const all = [receipt, ...loadReceipts().filter((r) => r.id !== receipt.id)];
  try {
    window.localStorage.setItem(KEY, JSON.stringify(all));
  } catch {
    // storage full or blocked: the receipt still shows for this visit
  }
  return all;
}

/** One case's receipts, newest first, and a way to add one. */
export function useReceipts(caseId: number) {
  const [all, setAll] = useState(loadReceipts);
  const add = useCallback((receipt: Receipt) => {
    setAll(saveReceipt(receipt));
  }, []);
  return { receipts: all.filter((r) => r.caseId === caseId), add };
}

const MOMENT = new Intl.DateTimeFormat("es-CL", {
  day: "numeric",
  month: "long",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
  timeZone: "America/Santiago",
});

/** When it was sent, in Chile: "6 de diciembre de 2026 a las 12:00". */
export const sentAt = (iso: string) => MOMENT.format(new Date(iso));
