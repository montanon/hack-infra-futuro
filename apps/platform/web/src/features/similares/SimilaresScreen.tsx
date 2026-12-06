import { SimilaresConsulta } from "@/components/SimilaresConsulta";

import { loadSimilares } from "./data";

// The similares screen: the consulta form wired to the typed client. The form and the report
// sections live in components/ until HIF-78 moves them here.
export function SimilaresScreen() {
  return <SimilaresConsulta load={loadSimilares} />;
}
