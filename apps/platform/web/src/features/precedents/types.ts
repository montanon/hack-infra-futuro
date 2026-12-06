// The frozen shape of the blind-test fixture (HIF-246). The fixture is written offline by
// scripts/precedentes from one real model run; this screen only replays it.

/** One of the 11 ICSARA chapters (hif_similares Theme slugs). */
export type ThemeId =
  | "descripcion_proyecto"
  | "normativa"
  | "pas"
  | "art11"
  | "contingencias"
  | "ficha_resumen"
  | "pladeco"
  | "planes_regionales"
  | "compatibilidad_territorial"
  | "compromisos_voluntarios"
  | "otras";

export type CoverageStatus = "cubierto" | "parcial" | "no_encontrado";

export interface RunInfo {
  /** ISO timestamp of the model run, e.g. "2026-12-06T10:05:00-03:00". */
  recorded_at: string;
  model: string;
  /** Plain-language description shown in the persistent chip. */
  input: string;
}

export interface Subject {
  expediente: string;
  name: string;
  /** SEIA typology letter as filed (inventory LETRA_TIPOLOGIA), e.g. "ñ.3". */
  tipologia?: string;
  comuna: string;
  instrument: "DIA" | "EIA";
  filed_on: string;
  lon: number;
  lat: number;
  /** Real SEA round-1 observations count (the hidden answer). */
  icsara1_total: number;
  /** ICSARA rounds and days from filing to RCA, from the inventory dates (the Impacto stat). */
  icsara_rounds: number | null;
  days_to_rca: number | null;
}

export interface FunnelStep {
  label: string;
  count: number;
}

export interface Precedent {
  expediente: string;
  name: string;
  comuna: string;
  filed_on: string;
  outcome: string;
  lon: number;
  lat: number;
  /** "primer ICSARA" | "solo segunda ronda" | "sin ICSARA analizado" */
  icsara: string;
  /** Whether its rows fed the matching. */
  used: boolean;
  n_obs: number;
}

export interface Chapter {
  id: ThemeId;
  number: number;
  title: string;
}

export interface Finding {
  id: string;
  theme: ThemeId;
  status: CoverageStatus;
  /** The generalised question the agent writes for this project (the advice). */
  advice: string;
  /** Where in the DIA it found it, e.g. "Cap. 1, 1.5.1"; null when not found. */
  where: string | null;
  precedent: {
    expediente: string;
    project: string;
    problem_id: string;
    /** SEA text as mined (may be truncated; shown as an excerpt). */
    quote: string;
  };
  /** Precedent frequency weight for the evaluador's ordering (rows in this theme). */
  weight: number;
  /**
   * The ICSARA observation the agent proposes to the evaluador for an open topic, in the SEA's
   * voice (HIF-257), from the same recorded run. Absent on cubierto findings.
   */
  icsara_draft?: string;
}

/** A shown side-by-side pair: agent warning before filing vs. the real SEA observation. */
export interface RevealPair {
  finding_id: string;
  sea_obs_id: string;
  /** Real ST5 ICSARA text (excerpt), hand-checked. */
  sea_text: string;
}

export interface Measured {
  /** Denominator: ST5 round-1 observations. */
  total: number;
  /** Of those, labelled catchable before filing by the team's gold. */
  detectable_total: number;
  /** Matches judged by a model; null when no validated run. */
  matched: number | null;
  matched_detectable: number | null;
  method: string;
}

export interface PrecedentsFixture {
  run: RunInfo;
  subject: Subject;
  funnel: FunnelStep[];
  precedents: Precedent[];
  chapters: Chapter[];
  findings: Finding[];
  reveal: RevealPair[];
  measured: Measured;
  /**
   * Short excerpts of the original ST5 DIA per chapter, to prefill the assisted filing form's
   * fields with the very text the recorded run read. Absent chapters have no field text.
   */
  dia_excerpts?: Partial<Record<ThemeId, string>>;
}
