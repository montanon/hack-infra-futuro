/**
 * Project symbols (size, grouping, outline) hold still inside a zoom band and change only
 * when the camera crosses a band edge, so the map stops reshuffling at every fractional zoom
 * (HIF-237). Bands are aligned to zoom 0: [0, 1.5), [1.5, 3), ...
 */
export const ZOOM_BAND = 1.5;

/** The representative (lowest) zoom of the band this zoom falls in. */
export function zoomBand(zoom: number): number {
  if (!Number.isFinite(zoom)) return 0;
  return Math.floor(zoom / ZOOM_BAND) * ZOOM_BAND;
}
