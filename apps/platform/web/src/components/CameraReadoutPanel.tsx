import type { CameraReadout } from "@/map/cameraReadout";

/**
 * The camera's numbers on screen, so the limits can be tuned against figures instead of
 * impressions: the constrain callback that keeps the view on Chile is otherwise invisible,
 * the map simply refuses to move. A clamped edge or the zoom floor is called out.
 */
export function CameraReadoutPanel({ camera }: { camera: CameraReadout }) {
  const clamped = camera.clampedLng || camera.clampedLat;
  return (
    <dl className="chile-map__camera" data-testid="camera-readout">
      <div>
        <dt>zoom</dt>
        <dd className={camera.atZoomFloor ? "is-clamped" : undefined}>
          {camera.zoom}
          {camera.atZoomFloor && " (floor)"}
        </dd>
      </div>
      <div>
        <dt>centre</dt>
        <dd className={clamped ? "is-clamped" : undefined}>
          {camera.centre}
          {clamped && " (clamped)"}
        </dd>
      </div>
      <div>
        <dt>pitch / bearing</dt>
        <dd>
          {camera.pitch} / {camera.bearing}
        </dd>
      </div>
      <div>
        <dt>limits</dt>
        <dd>{camera.limits}</dd>
      </div>
    </dl>
  );
}
