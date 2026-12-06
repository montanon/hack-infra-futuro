import { useEffect, useRef, useState } from "react";
import { Marker, type Map as MaplibreMap } from "maplibre-gl";

import type { SimilaresQuery, SimilaresResult } from "@/api/client";
import { clearSimilaresResult, drawSimilaresResult } from "@/map/similaresLayers";
import type { Tipologia } from "@/map/tipologias";

import { SimilaresReport } from "./SimilaresReport";
import { TipologiaCombobox } from "./TipologiaCombobox";

type State =
  | { kind: "idle" }
  | { kind: "loading" }
  | { kind: "error"; message: string }
  | { kind: "ready"; report: SimilaresResult };

interface Props {
  /** The map view's own map: the consulta listens on it, it never builds one. */
  map: MaplibreMap;
  load: (query: SimilaresQuery) => Promise<SimilaresResult>;
}

interface Point {
  lng: number;
  lat: number;
}

function formatPoint(point: Point): string {
  return `${point.lat.toFixed(4)}, ${point.lng.toFixed(4)}`;
}

/**
 * The consulta on the map view: the map is the input. A double-click on any point takes it as
 * the consulta's location and fires the full prediction for it and the chosen tipología —
 * there is no coordinate form. The point stays visibly marked, and another double-click
 * redoes the consulta from the new point. The report renders beside the point, over the same
 * map the user double-clicked.
 */
export function SimilaresConsulta({ map, load }: Props) {
  const [tipologia, setTipologia] = useState<Tipologia | null>(null);
  const [point, setPoint] = useState<Point | null>(null);
  const [state, setState] = useState<State>({ kind: "idle" });

  // The dblclick listener attaches once per map; it reads the live tipología and loader
  // through refs so a keystroke never re-attaches it.
  const tipologiaRef = useRef(tipologia);
  const loadRef = useRef(load);
  const markerRef = useRef<Marker | null>(null);
  // Token of the latest consulta: a slow earlier response never overwrites a newer point.
  const requestRef = useRef(0);
  useEffect(() => {
    tipologiaRef.current = tipologia;
    loadRef.current = load;
  });

  useEffect(() => {
    // Here the double-click means consulta, not zoom.
    map.doubleClickZoom.disable();
    const onDblclick = (event: { lngLat: Point }) => {
      const clicked = event.lngLat;
      // Only a combobox choice counts — typed text that was never selected is not a tipología.
      const elegida = tipologiaRef.current;
      if (elegida === null) {
        setState({ kind: "error", message: "Elige una tipología antes de consultar un punto." });
        return;
      }
      // Only a validated consulta marks the map: the marked point is always the queried one.
      setPoint({ lng: clicked.lng, lat: clicked.lat });
      const existing = markerRef.current;
      if (existing === null) {
        markerRef.current = new Marker().setLngLat(clicked).addTo(map);
      } else {
        existing.setLngLat(clicked);
      }
      const token = ++requestRef.current;
      setState({ kind: "loading" });
      // try/catch around everything, never `.then(ok, err)`: a throw inside the success path
      // (e.g. MapLibre rejecting a frame, HIF-159) rejects the promise `.then` returns —
      // unobserved — and the error handler never runs. Every failure must end the loading
      // state with a visible message; the spinner never spins forever.
      void (async () => {
        try {
          const report = await loadRef.current({
            lon: clicked.lng,
            lat: clicked.lat,
            letraTipologia: elegida.letra,
          });
          if (token !== requestRef.current) return;
          // The map tells the same story as the panel: markers for the similars, lines
          // back to the consulted point, and one frame for the whole set. A re-run
          // rewrites the same source — nothing accumulates.
          drawSimilaresResult(map, { lng: clicked.lng, lat: clicked.lat }, report.similars);
          setState({ kind: "ready", report });
        } catch (err: unknown) {
          if (token !== requestRef.current) return;
          // A failed re-run leaves no stale result on the map, like the panel shows none.
          clearSimilaresResult(map);
          setState({
            kind: "error",
            message: err instanceof Error ? err.message : "Error al cargar el informe",
          });
        }
      })();
    };
    map.on("dblclick", onDblclick);
    return () => {
      map.off("dblclick", onDblclick);
      map.doubleClickZoom.enable();
      markerRef.current?.remove();
      markerRef.current = null;
      clearSimilaresResult(map);
    };
  }, [map]);

  const clearConsulta = () => {
    setPoint(null);
    setState({ kind: "idle" });
    markerRef.current?.remove();
    markerRef.current = null;
    clearSimilaresResult(map);
  };

  return (
    <>
      <div className="similares-consulta__controls">
        <TipologiaCombobox value={tipologia} onChange={setTipologia} />
        <p className="similares-consulta__hint">Doble clic en el mapa para consultar ese punto.</p>
        {point !== null && (
          <p className="similares-consulta__point" data-testid="punto-consulta">
            Punto consultado: {formatPoint(point)}
          </p>
        )}
        {point !== null && (
          <button type="button" className="similares-consulta__clear" onClick={clearConsulta}>
            Limpiar consulta
          </button>
        )}
        {state.kind === "loading" && <p role="status">Cargando informe…</p>}
        {state.kind === "error" && <p role="alert">{state.message}</p>}
      </div>
      {state.kind === "ready" && (
        <div className="similares-consulta__report">
          <SimilaresReport report={state.report} />
        </div>
      )}
    </>
  );
}
