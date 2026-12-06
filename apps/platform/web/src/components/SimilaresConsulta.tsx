import { useState } from "react";

import type { SimilaresQuery, SimilaresResult } from "@/api/client";

import { SimilaresReport } from "./SimilaresReport";

type State =
  | { kind: "idle" }
  | { kind: "loading" }
  | { kind: "error"; message: string }
  | { kind: "ready"; report: SimilaresResult };

interface Props {
  load: (query: SimilaresQuery) => Promise<SimilaresResult>;
}

function parseNumber(raw: string): number | null {
  const value = Number(raw);
  return raw.trim() !== "" && Number.isFinite(value) ? value : null;
}

/**
 * The consulta form: a point, a tipología, an optional comuna and an optional costo.
 * Submitting loads the report through the typed client; loading, error and empty are three
 * distinct screens.
 */
export function SimilaresConsulta({ load }: Props) {
  const [lat, setLat] = useState("");
  const [lon, setLon] = useState("");
  const [tipologia, setTipologia] = useState("");
  const [comuna, setComuna] = useState("");
  const [costo, setCosto] = useState("");
  const [state, setState] = useState<State>({ kind: "idle" });

  const submit = (event: React.SyntheticEvent) => {
    event.preventDefault();
    const parsedLat = parseNumber(lat);
    const parsedLon = parseNumber(lon);
    if (parsedLat === null || parsedLon === null) {
      setState({ kind: "error", message: "Latitud y longitud deben ser números." });
      return;
    }
    if (tipologia.trim() === "") {
      setState({ kind: "error", message: "La tipología es obligatoria." });
      return;
    }
    const query: SimilaresQuery = {
      lon: parsedLon,
      lat: parsedLat,
      letraTipologia: tipologia.trim(),
    };
    if (comuna.trim() !== "") query.comuna = comuna.trim();
    const parsedCosto = parseNumber(costo);
    if (parsedCosto !== null) query.inversionUs = parsedCosto;
    setState({ kind: "loading" });
    void load(query).then(
      (report) => {
        setState({ kind: "ready", report });
      },
      (err: unknown) => {
        setState({
          kind: "error",
          message: err instanceof Error ? err.message : "Error al cargar el informe",
        });
      }
    );
  };

  return (
    <div className="similares-consulta">
      <form
        onSubmit={submit}
        aria-label="Consulta de proyectos similares"
        className="similares-form"
      >
        <label>
          Latitud
          <input
            name="lat"
            inputMode="decimal"
            value={lat}
            onChange={(e) => {
              setLat(e.target.value);
            }}
            placeholder="-33.44"
          />
        </label>
        <label>
          Longitud
          <input
            name="lon"
            inputMode="decimal"
            value={lon}
            onChange={(e) => {
              setLon(e.target.value);
            }}
            placeholder="-70.66"
          />
        </label>
        <label>
          Tipología (letra)
          <input
            name="tipologia"
            value={tipologia}
            onChange={(e) => {
              setTipologia(e.target.value);
            }}
            placeholder="x.1"
          />
        </label>
        <label>
          Comuna (opcional)
          <input
            name="comuna"
            value={comuna}
            onChange={(e) => {
              setComuna(e.target.value);
            }}
          />
        </label>
        <label>
          Costo US$ (opcional)
          <input
            name="costo"
            inputMode="decimal"
            value={costo}
            onChange={(e) => {
              setCosto(e.target.value);
            }}
          />
        </label>
        <button type="submit" disabled={state.kind === "loading"}>
          Consultar
        </button>
      </form>

      {state.kind === "loading" && <p>Cargando informe…</p>}
      {state.kind === "error" && <p role="alert">{state.message}</p>}
      {state.kind === "ready" && <SimilaresReport report={state.report} />}
    </div>
  );
}
