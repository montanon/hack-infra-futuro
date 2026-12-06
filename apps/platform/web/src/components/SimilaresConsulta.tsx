import { useEffect, useRef, useState } from "react";
import { Marker, type Map as MaplibreMap } from "maplibre-gl";

import type { SimilaresQuery, SimilaresResult } from "@/api/client";
import { ChileMap } from "@/components/ChileMap";

import { SimilaresReport } from "./SimilaresReport";

type State =
  | { kind: "idle" }
  | { kind: "loading" }
  | { kind: "error"; message: string }
  | { kind: "ready"; report: SimilaresResult };

interface Props {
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
 * The consulta: the map is the input. A double-click on any point takes it as the consulta's
 * location and fires the full prediction for it and the chosen tipología — there is no
 * coordinate form. The point stays visibly marked, and another double-click redoes the
 * consulta from the new point.
 */
export function SimilaresConsulta({ load }: Props) {
  const [map, setMap] = useState<MaplibreMap | null>(null);
  const [tipologia, setTipologia] = useState("");
  const [point, setPoint] = useState<Point | null>(null);
  const [state, setState] = useState<State>({ kind: "idle" });

  // The dblclick listener attaches once per map; it reads the live tipología and loader
  // through refs so a keystroke never re-attaches it.
  const tipologiaRef = useRef(tipologia);
  const loadRef = useRef(load);
  const markerRef = useRef<Marker | null>(null);
  useEffect(() => {
    tipologiaRef.current = tipologia;
    loadRef.current = load;
  });

  useEffect(() => {
    if (map === null) return;
    // Here the double-click means consulta, not zoom.
    map.doubleClickZoom.disable();
    const onDblclick = (event: { lngLat: Point }) => {
      const clicked = event.lngLat;
      setPoint({ lng: clicked.lng, lat: clicked.lat });
      const existing = markerRef.current;
      if (existing === null) {
        markerRef.current = new Marker().setLngLat(clicked).addTo(map);
      } else {
        existing.setLngLat(clicked);
      }
      const letra = tipologiaRef.current.trim();
      if (letra === "") {
        setState({ kind: "error", message: "Elige una tipología antes de consultar un punto." });
        return;
      }
      setState({ kind: "loading" });
      void loadRef.current({ lon: clicked.lng, lat: clicked.lat, letraTipologia: letra }).then(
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
    map.on("dblclick", onDblclick);
    return () => {
      map.off("dblclick", onDblclick);
      map.doubleClickZoom.enable();
      markerRef.current?.remove();
      markerRef.current = null;
    };
  }, [map]);

  return (
    <div className="similares-consulta">
      <ChileMap onMapReady={setMap} />
      <div className="similares-consulta__controls">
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
        <p className="similares-consulta__hint">Doble clic en el mapa para consultar ese punto.</p>
        {point !== null && (
          <p className="similares-consulta__point" data-testid="punto-consulta">
            Punto consultado: {formatPoint(point)}
          </p>
        )}
        {state.kind === "loading" && <p role="status">Cargando informe…</p>}
        {state.kind === "error" && <p role="alert">{state.message}</p>}
      </div>
      {state.kind === "ready" && (
        <div className="similares-consulta__report">
          <SimilaresReport report={state.report} />
        </div>
      )}
    </div>
  );
}
