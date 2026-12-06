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
  | { kind: "error"; message: string; retry: boolean }
  | { kind: "ready"; report: SimilaresResult };

interface Props {
  /** The map view's own map: the consulta listens on it, it never builds one. */
  map: MaplibreMap;
  load: (query: SimilaresQuery) => Promise<SimilaresResult>;
  /** Called when a consulta starts, so the screen can clear what would cover the report. */
  onConsulta?: () => void;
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
export function SimilaresConsulta({ map, load, onConsulta }: Props) {
  const [tipologia, setTipologia] = useState<Tipologia | null>(null);
  const [point, setPoint] = useState<Point | null>(null);
  const [state, setState] = useState<State>({ kind: "idle" });

  // The dblclick listener attaches once per map; it reads the live tipología and loader
  // through refs so a keystroke never re-attaches it.
  const tipologiaRef = useRef(tipologia);
  const loadRef = useRef(load);
  const onConsultaRef = useRef(onConsulta);
  const markerRef = useRef<Marker | null>(null);
  // Token of the latest consulta: a slow earlier response never overwrites a newer point.
  const requestRef = useRef(0);
  useEffect(() => {
    tipologiaRef.current = tipologia;
    loadRef.current = load;
    onConsultaRef.current = onConsulta;
  });

  // Runs the consulta for a point; also what "Reintentar" calls after a failure. Any throw
  // on the way (a failed request, or a response the map cannot draw) ends in the error state,
  // never on a permanent "Cargando informe…" (J-21).
  const runRef = useRef<(clicked: Point, elegida: Tipologia) => void>(() => undefined);
  const lastRef = useRef<{ point: Point; tipologia: Tipologia } | null>(null);
  useEffect(() => {
    runRef.current = (clicked, elegida) => {
      lastRef.current = { point: clicked, tipologia: elegida };
      const token = ++requestRef.current;
      setState({ kind: "loading" });
      loadRef
        .current({ lon: clicked.lng, lat: clicked.lat, letraTipologia: elegida.letra })
        .then((report) => {
          if (token !== requestRef.current) return;
          // The map tells the same story as the panel: markers for the similars, lines
          // back to the consulted point, and one frame for the whole set. A re-run
          // rewrites the same source — nothing accumulates.
          drawSimilaresResult(map, { lng: clicked.lng, lat: clicked.lat }, report.similars);
          setState({ kind: "ready", report });
        })
        .catch((err: unknown) => {
          if (token !== requestRef.current) return;
          try {
            // A failed re-run leaves no stale result on the map, like the panel shows none.
            clearSimilaresResult(map);
          } finally {
            setState({
              kind: "error",
              message: err instanceof Error ? err.message : "Error al cargar el informe",
              retry: true,
            });
          }
        });
    };
  });

  useEffect(() => {
    // Here the double-click means consulta, not zoom.
    map.doubleClickZoom.disable();
    const onDblclick = (event: { lngLat: Point }) => {
      const clicked = event.lngLat;
      // Only a combobox choice counts — typed text that was never selected is not a tipología.
      const elegida = tipologiaRef.current;
      if (elegida === null) {
        setState({
          kind: "error",
          message: "Elige una tipología antes de consultar un punto.",
          retry: false,
        });
        return;
      }
      // The report takes the right edge: whatever else sits there gives way (release review).
      onConsultaRef.current?.();
      // Only a validated consulta marks the map: the marked point is always the queried one.
      setPoint({ lng: clicked.lng, lat: clicked.lat });
      const existing = markerRef.current;
      if (existing === null) {
        markerRef.current = new Marker().setLngLat(clicked).addTo(map);
      } else {
        existing.setLngLat(clicked);
      }
      runRef.current({ lng: clicked.lng, lat: clicked.lat }, elegida);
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

  const retry = () => {
    const last = lastRef.current;
    if (last !== null) runRef.current(last.point, last.tipologia);
  };

  const clearConsulta = () => {
    setPoint(null);
    setState({ kind: "idle" });
    lastRef.current = null;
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
        {state.kind === "error" && state.retry && (
          <button type="button" className="similares-consulta__clear" onClick={retry}>
            Reintentar
          </button>
        )}
      </div>
      {state.kind === "ready" && (
        <div className="similares-consulta__report">
          <SimilaresReport report={state.report} />
        </div>
      )}
    </>
  );
}
