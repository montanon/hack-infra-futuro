// Test data shaped like the API's answers (synthetic: no real observation text, no people).
import type { Case, CaseDocument, Icsara } from "./data";

export const AWAITING: Case = {
  id: 42,
  state: "awaiting_adenda",
  mode: "simulation",
  version: 3,
  facts: [],
  kernel_sha256: "f".repeat(64),
  history: [
    {
      seq: 0,
      kind: "assumption",
      event: null,
      actor: null,
      from_state: "filed",
      to_state: "filed",
      legal_source: "El caso se toma desde su ingreso al SEIA.",
      guards: [],
      inferred: false,
      kernel_sha256: "f".repeat(64),
      recorded_at: "2026-11-01T13:00:00Z",
      occurred_at: null,
    },
    {
      seq: 1,
      kind: "step",
      event: "admit",
      actor: "sea",
      from_state: "filed",
      to_state: "admitted",
      legal_source: "RSEIA art. 31",
      guards: [],
      inferred: false,
      kernel_sha256: "f".repeat(64),
      recorded_at: "2026-12-06T05:00:00Z",
      occurred_at: "2026-11-02T13:00:00Z",
    },
    {
      seq: 2,
      kind: "step",
      event: "issue_icsara",
      actor: "sea",
      from_state: "admitted",
      to_state: "awaiting_adenda",
      legal_source: "RSEIA arts. 38, 50",
      guards: [],
      inferred: false,
      kernel_sha256: "f".repeat(64),
      recorded_at: "2026-12-06T05:00:00Z",
      occurred_at: "2026-11-20T13:00:00Z",
    },
  ],
  enabled: [
    {
      event: "file_adenda",
      to_state: "adenda_review",
      legal_source: "RSEIA art. 38",
      missing_guards: [],
      inferred: false,
    },
    {
      event: "withdraw",
      to_state: "withdrawn",
      legal_source: "Ley 19.880 art. 42",
      missing_guards: [],
      inferred: false,
    },
  ],
};

export const IN_REVIEW: Case = {
  ...AWAITING,
  state: "adenda_review",
  version: 4,
  enabled: [],
};

export const ICSARA: Icsara = {
  id: 7,
  sequence: 1,
  kind: "icsara",
  answer_due_on: "2027-02-15",
  observations: [
    {
      id: 101,
      obs_key: "R1-C1-001",
      chapter_no: "1",
      chapter_title: "Descripción del proyecto",
      number: "1",
      text: "Aclare el trazado.",
    },
    {
      id: 102,
      obs_key: "R1-C2-001",
      chapter_no: "2",
      chapter_title: null,
      number: "1",
      text: null,
    },
  ],
};

export const UPLOADED: CaseDocument = {
  id: 9,
  name: "Anexo 3.pdf",
  kind: "other",
  bytes: 2_500_000,
  sha256: "a".repeat(64),
  uploaded_at: "2026-12-06T05:00:00Z",
  parse_status: "ok",
  page_count: 12,
};
