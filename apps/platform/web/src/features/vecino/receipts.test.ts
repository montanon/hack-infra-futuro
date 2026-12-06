// The receipts kept in this browser, and the legal notes the Participa tab cites.
import { beforeEach, describe, expect, it } from "vitest";

import { afterNotes, durationNotes } from "./legalNotes";
import { loadReceipts, saveReceipt, type Receipt } from "./receipts";

const RECEIPT: Receipt = {
  id: 77,
  caseId: 5,
  processId: 31,
  window: "Participación ciudadana · ronda 1",
  lastDay: "2026-12-20",
  submittedAt: "2026-12-06T15:00:00Z",
  text: "Me preocupa el agua del estero.",
};

beforeEach(() => {
  window.localStorage.clear();
});

describe("receipts", () => {
  it("reads a corrupt or foreign store as no receipts", () => {
    window.localStorage.setItem("hif.vecino.receipts", "{no es json");
    expect(loadReceipts()).toEqual([]);
    window.localStorage.setItem("hif.vecino.receipts", JSON.stringify([{ id: "x" }, RECEIPT]));
    expect(loadReceipts()).toEqual([RECEIPT]);
  });

  it("keeps the newest first and one receipt per observation", () => {
    saveReceipt(RECEIPT);
    saveReceipt({ ...RECEIPT, id: 78 });
    saveReceipt(RECEIPT);
    expect(loadReceipts().map((r) => r.id)).toEqual([77, 78]);
  });
});

describe("legal notes", () => {
  it("gives only the instrument's rule when it is known, and both otherwise", () => {
    expect(durationNotes("pac", "EIA")).toEqual([expect.stringContaining("60 días")]);
    expect(durationNotes("pac", "DIA")).toEqual([expect.stringContaining("art. 30 bis")]);
    expect(durationNotes("pac")).toHaveLength(2);
    expect(durationNotes("pac_new_round").join(" ")).toMatch(/30 días.*10 días/);
    expect(durationNotes("pcpi")).toEqual([]);
  });

  it("names the RCA answer and the right to claim with their articles", () => {
    const notes = afterNotes("EIA").join(" ");
    expect(notes).toContain("RCA");
    expect(notes).toContain("Ley 19.300, art. 20");
    expect(notes).toContain("art. 29");
  });
});
