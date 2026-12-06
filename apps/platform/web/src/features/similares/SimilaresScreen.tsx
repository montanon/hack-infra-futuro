import { SimilaresConsulta } from "@/components/SimilaresConsulta";

import { loadSimilares } from "./data";

import "./similares.css";

// The similares screen: the map is the consulta's input (double-click picks the point), wired
// to the typed client. The consulta and the report sections live in components/ until HIF-78
// moves them here.
export function SimilaresScreen() {
  return <SimilaresConsulta load={loadSimilares} />;
}
