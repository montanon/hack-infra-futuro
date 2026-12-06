// Static snapshot schema for the recorded SEIA evaluator CLI benchmark (HIF-147 / HIF-265).
// Data comes verbatim from docs/research/hif-147-seia-evaluator-results.md; nothing runs live here.

export type EvaluatorVariantStatus = "ok" | "failed";

export interface EvaluatorVariant {
  id: string;
  label: string;
  model: string;
  runs: number;
  status: EvaluatorVariantStatus;
  recommended: boolean;
  avg_observations: number | null;
  recall_detectable: number | null;
  recall_expert: number | null;
  precision_formal: number | null;
  precision_clarifications: number | null;
  repetition: number | null;
  seconds_per_run: number;
  cost_usd_per_run: number | null;
}

export interface EvaluatorBenchmarkCase {
  expediente: string;
  name: string;
  instrument: "DIA" | "EIA";
  round: number;
  input_sha256: string;
  detectable_gold: number;
  expert_gold: number;
}

export interface EvaluatorBenchmarkSnapshot {
  recorded_at: string;
  case: EvaluatorBenchmarkCase;
  best_variant_id: string;
  source_doc: string;
  cli_module: string;
  caveat_title: string;
  caveat_body: string;
  takeaways: string[];
  variants: EvaluatorVariant[];
}
