import { useCallback, useEffect, useRef, useState } from "react";
import { Marker, type Map as MaplibreMap } from "maplibre-gl";

import type { SimilaresQuery, SimilaresResult } from "@/api/client";
import { POLL_MS, shouldPoll } from "@/lib/similaresObservaciones";
import { clearSimilaresResult, drawSimilaresResult } from "@/map/similaresLayers";
import type { Tipologia } from "@/map/tipologias";

import { SimilaresPrompt } from "./SimilaresPrompt";
import { SimilaresReport } from "./SimilaresReport";
import { TipologiaCombobox } from "./TipologiaCombobox";
import { useMapReady } from "./useMapReady";

interface Point {
  lng: number;
  lat: number;
}

type Consulta =
  | { kind: "idle" }
  | { kind: "loading"; point: Point }
  | { kind: "error"; point: Point; message: string }
  | { kind: "ready"; point: Point; report: SimilaresResult };

interface Props {
  /** The map view's own map: the consulta listens on it, it never builds one. */
  map: MaplibreMap;
  /** Optional readiness override when the parent already tracks `ChileMap`'s `onMapReady`. */
  mapReady?: boolean;
  load: (query: SimilaresQuery) => Promise<SimilaresResult>;
  /** Called when a consulta starts, so the screen can clear what would cover the report. */
  onConsulta?: () => void;
  /** Opens the e-SEIA ficha of a similar. */
  onOpenFicha?: (seiaId: number) => void;
  /** Called with true when the right-hand report panel shows and false when it goes away. */
  onReportOpenChange?: (open: boolean) => void;
}

function formatPoint(point: Point): string {
  return `${point.lat.toFixed(4)}, ${point.lng.toFixed(4)}`;
}

/**
 * The consulta on the map view, driven by gestures (HIF-169): the map is the input and the
 * tipología selector is NOT permanent. A double-click on any point opens the selector right
 * at that point, and only choosing a tipología in it fires the full prediction for the
 * point — the gesture alone never consults. Cancelling the selector leaves the map without
 * an active consulta. The point stays visibly marked, and another double-click reopens the
 * selector there; choosing again redoes the consulta. The report renders beside the point,
 * over the same map the user double-clicked.
 */
export function SimilaresConsulta({
  map,
  mapReady: mapReadyProp,
  load,
  onConsulta,
  onOpenFicha,
  onReportOpenChange,
}: Props) {
  const mapReady = useMapReady(map, mapReadyProp);
  // The point the user asked to consult (via double-click or the button). While the basemap is
  // still loading, the point stays queued and opens the selector as soon as the map is ready.
  const [requestedPoint, setRequestedPoint] = useState<Point | null>(null);
  const waitingForMap = requestedPoint !== null && !mapReady;
  const picker = mapReady ? requestedPoint : null;
  const [consulta, setConsulta] = useState<Consulta>({ kind: "idle" });
  // Bumped on every map move while the selector is open, so it re-projects and stays glued
  // to its point — the picker's position is computed at render, never cached stale.
  const [, setFrame] = useState(0);

  // The loader and the live picker are read through refs so neither re-attaches a listener.
  const loadRef = useRef(load);
  const onConsultaRef = useRef(onConsulta);
  const onReportOpenChangeRef = useRef(onReportOpenChange);
  // The last consulta run, so "Reintentar" repeats it after a failure (J-21).
  const lastRef = useRef<{ point: Point; tipologia: Tipologia } | null>(null);
  const pickerRef = useRef<Point | null>(null);
  const markerRef = useRef<Marker | null>(null);
  // The pending re-load while some similar's index is still downloading (HIF-243).
  const pollRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  // Token of the latest consulta: a slow earlier response never overwrites a newer point,
  // and a cancelled or reopened consulta never comes back to life.
  const requestRef = useRef(0);
  useEffect(() => {
    loadRef.current = load;
    onConsultaRef.current = onConsulta;
    onReportOpenChangeRef.current = onReportOpenChange;
    pickerRef.current = picker;
  });

  // Track the camera: a pan or zoom re-renders the open picker at the point's new pixel.
  useEffect(() => {
    const onMove = () => {
      if (pickerRef.current !== null) setFrame((frame) => frame + 1);
    };
    map.on("move", onMove);
    return () => {
      map.off("move", onMove);
    };
  }, [map]);

  const reportOpen = consulta.kind !== "idle" && picker === null;
  useEffect(() => {
    onReportOpenChangeRef.current?.(reportOpen);
    return () => {
      onReportOpenChangeRef.current?.(false);
    };
  }, [reportOpen]);

  const stopPolling = useCallback(() => {
    if (pollRef.current !== null) clearTimeout(pollRef.current);
    pollRef.current = null;
  }, []);
  useEffect(() => stopPolling, [stopPolling]);

  const requestPoint = useCallback(
    (point: Point) => {
      // A new point abandons whatever was in flight; the last finished report stays until
      // the user chooses again or cancels.
      stopPolling();
      requestRef.current += 1;
      setRequestedPoint(point);
    },
    [stopPolling]
  );

  const clearConsulta = () => {
    stopPolling();
    requestRef.current += 1;
    setRequestedPoint(null);
    setConsulta({ kind: "idle" });
    lastRef.current = null;
    markerRef.current?.remove();
    markerRef.current = null;
    clearSimilaresResult(map);
  };

  useEffect(() => {
    // Here the double-click means consulta, not zoom.
    map.doubleClickZoom.disable();
    const onDblclick = (event: { lngLat: Point }) => {
      requestPoint({ lng: event.lngLat.lng, lat: event.lngLat.lat });
    };
    map.on("dblclick", onDblclick);
    return () => {
      map.off("dblclick", onDblclick);
      map.doubleClickZoom.enable();
      markerRef.current?.remove();
      markerRef.current = null;
      clearSimilaresResult(map);
    };
  }, [map, requestPoint]);

  const consultarCenter = () => {
    const center = map.getCenter();
    requestPoint({ lng: center.lng, lat: center.lat });
  };

  const choose = (tipologia: Tipologia) => {
    if (picker === null) return;
    const point = picker;
    setRequestedPoint(null);
    // The report takes the right edge: whatever else sits there gives way (release review).
    onConsultaRef.current?.();
    // Only a validated consulta marks the map: the marked point is always the queried one.
    const existing = markerRef.current;
    if (existing === null) {
      markerRef.current = new Marker().setLngLat(point).addTo(map);
    } else {
      existing.setLngLat(point);
    }
    run(point, tipologia);
  };

  // While an index downloads, re-load every POLL_MS and swap the report in place: the shown
  // report never goes back to "loading". A failed re-load keeps it and tries again.
  const schedulePoll = (
    point: Point,
    tipologia: Tipologia,
    token: number,
    polls: number,
    report: SimilaresResult
  ) => {
    if (!shouldPoll(report.similars, polls)) return;
    pollRef.current = setTimeout(() => {
      void (async () => {
        let next = report;
        try {
          next = await loadRef.current({
            lon: point.lng,
            lat: point.lat,
            letraTipologia: tipologia.letra,
          });
        } catch {
          // keep what is shown
        }
        if (token !== requestRef.current) return;
        if (next !== report) setConsulta({ kind: "ready", point, report: next });
        schedulePoll(point, tipologia, token, polls + 1, next);
      })();
    }, POLL_MS);
  };

  // Runs the consulta for a point; also what "Reintentar" calls after a failure (J-21).
  const run = (point: Point, tipologia: Tipologia) => {
    lastRef.current = { point, tipologia };
    stopPolling();
    const token = ++requestRef.current;
    setConsulta({ kind: "loading", point });
    // try/catch around everything, never `.then(ok, err)`: a throw inside the success path
    // (e.g. MapLibre rejecting a frame, HIF-159) rejects the promise `.then` returns —
    // unobserved — and the error handler never runs. Every failure must end the loading
    // state with a visible message; the spinner never spins forever.
    void (async () => {
      try {
        const report = await loadRef.current({
          lon: point.lng,
          lat: point.lat,
          letraTipologia: tipologia.letra,
        });
        if (token !== requestRef.current) return;
        // The map tells the same story as the panel: markers for the similars, lines
        // back to the consulted point, and one frame for the whole set. A re-run
        // rewrites the same source — nothing accumulates.
        drawSimilaresResult(map, point, report.similars);
        setConsulta({ kind: "ready", point, report });
        schedulePoll(point, tipologia, token, 0, report);
      } catch (err: unknown) {
        if (token !== requestRef.current) return;
        // A failed re-run leaves no stale result on the map, like the panel shows none.
        clearSimilaresResult(map);
        setConsulta({
          kind: "error",
          point,
          message: err instanceof Error ? err.message : "Error al cargar el informe",
        });
      }
    })();
  };

  return (
    <>
      <SimilaresPrompt waitingForMap={waitingForMap} onConsultar={consultarCenter} />
      {picker !== null ? (
        <div
          className="similares-consulta__picker"
          role="dialog"
          aria-label="Selector de tipología"
          style={{
            // Anchored at the consulted point: the selector IS the consulta's context.
            left: map.project({ lng: picker.lng, lat: picker.lat }).x,
            top: map.project({ lng: picker.lng, lat: picker.lat }).y,
          }}
        >
          <div className="similares-consulta__picker-body">
            <p className="similares-consulta__point" data-testid="punto-consulta">
              Consultar el punto {formatPoint(picker)}
            </p>
            <TipologiaCombobox value={null} onChange={choose} />
          </div>
          <button
            type="button"
            aria-label="Cancelar consulta"
            className="similares-consulta__clear"
            onClick={clearConsulta}
          >
            ×
          </button>
        </div>
      ) : null}
      {consulta.kind !== "idle" && picker === null ? (
        <ConsultaReportPanel
          consulta={consulta}
          map={map}
          onClear={clearConsulta}
          onRetry={() => {
            const last = lastRef.current;
            if (last !== null) run(last.point, last.tipologia);
          }}
          onOpenFicha={onOpenFicha}
        />
      ) : null}
    </>
  );
}

interface ReportPanelProps {
  consulta: Exclude<Consulta, { kind: "idle" }>;
  map: MaplibreMap;
  onClear: () => void;
  onRetry: () => void;
  onOpenFicha: ((seiaId: number) => void) | undefined;
}

function ConsultaReportPanel({
  consulta,
  map,
  onClear,
  onRetry,
  onOpenFicha,
}: ReportPanelProps) {
  return (
    <div className="similares-consulta__report">
      {consulta.kind !== "ready" && (
        <header className="similares-consulta__report-head">
          <p className="similares-consulta__point" data-testid="punto-consulta">
            Punto consultado: {formatPoint(consulta.point)}
          </p>
          <button type="button" className="similares-consulta__clear" onClick={onClear}>
            Limpiar consulta
          </button>
        </header>
      )}
      {consulta.kind === "loading" && <p role="status">Cargando informe…</p>}
      {consulta.kind === "error" && (
        <>
          <p role="alert">{consulta.message}</p>
          <button type="button" className="similares-consulta__clear" onClick={onRetry}>
            Reintentar
          </button>
          <p className="similares-consulta__hint">
            Doble clic en el mapa para reintentar en otro punto.
          </p>
        </>
      )}
      {consulta.kind === "ready" && (
        <SimilaresReport
          report={consulta.report}
          point={consulta.point}
          onClear={onClear}
          onOpenFicha={onOpenFicha}
          onSelectSimilar={(id) => {
            const similar = consulta.report.similars.find((s) => s.id_expediente === id);
            const lon = similar?.lon ?? null;
            const lat = similar?.lat ?? null;
            if (lon !== null && lat !== null) {
              map.easeTo({ center: [lon, lat] });
            }
          }}
        />
      )}
    </div>
  );
}
