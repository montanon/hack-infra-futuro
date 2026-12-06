import { describe, expect, it } from "vitest";

import { describeCamera } from "./cameraReadout";
import { CHILE_BOUNDS, MIN_ZOOM } from "./mapStyle";

const [[west, south], [east, north]] = CHILE_BOUNDS as [[number, number], [number, number]];

const santiago = { lng: -70.6693, lat: -33.4489, zoom: 6.2345, pitch: 45.4, bearing: 12.6 };

describe("describeCamera", () => {
  it("rounds the camera to figures a person can read off and quote", () => {
    const readout = describeCamera(santiago);
    expect(readout.zoom).toBe("6.23");
    expect(readout.centre).toBe("-70.669, -33.449");
    expect(readout.pitch).toBe("45°");
    expect(readout.bearing).toBe("13°");
  });

  it("shows a hair west of north as 0°, not -0°", () => {
    expect(describeCamera({ ...santiago, bearing: -0.4 }).bearing).toBe("0°");
  });

  it("states the limits in force, so the numbers explain themselves", () => {
    const readout = describeCamera(santiago);
    expect(readout.limits).toContain(String(MIN_ZOOM));
    expect(readout.limits).toContain(String(west));
    expect(readout.limits).toContain(String(north));
  });

  it("reports nothing clamped while the camera is over the middle of the country", () => {
    const readout = describeCamera(santiago);
    expect(readout.atZoomFloor).toBe(false);
    expect(readout.clampedLng).toBe(false);
    expect(readout.clampedLat).toBe(false);
  });

  it("flags the zoom floor, which is otherwise invisible: the map just stops zooming out", () => {
    expect(describeCamera({ ...santiago, zoom: MIN_ZOOM }).atZoomFloor).toBe(true);
    expect(describeCamera({ ...santiago, zoom: MIN_ZOOM + 0.5 }).atZoomFloor).toBe(false);
  });

  it("flags which edge the constrain is holding the centre against", () => {
    expect(describeCamera({ ...santiago, lng: east }).clampedLng).toBe(true);
    expect(describeCamera({ ...santiago, lng: west }).clampedLng).toBe(true);
    expect(describeCamera({ ...santiago, lat: north }).clampedLat).toBe(true);
    expect(describeCamera({ ...santiago, lat: south }).clampedLat).toBe(true);
  });

  it("does not call a centre near an edge clamped", () => {
    expect(describeCamera({ ...santiago, lng: east - 0.5 }).clampedLng).toBe(false);
  });
});
