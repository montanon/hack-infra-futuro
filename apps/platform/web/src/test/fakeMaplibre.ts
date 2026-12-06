/**
 * The fake MapLibre the component tests drive.
 *
 * jsdom has no WebGL, so no test renders a real map: they assert on what the component asks
 * MapLibre to do. Shared between the test files so the fake is written once — it had grown
 * past the megafile limit inside one of them.
 *
 * `fitBounds` and `flyTo` resolve `moveend` synchronously, which keeps the scripted tour fast
 * and deterministic.
 */

export type Handler = (event: unknown) => void;

export interface FakeFlyToOptions {
  center: [number, number];
  zoom: number;
  pitch: number;
}

export interface FakeFitBoundsCall {
  bounds: unknown;
  options: unknown;
}

/** A GeoJSON source as MapLibre returns it from `getSource`: its data, rewritable via `setData`. */
export class FakeGeoJSONSource {
  static instances: FakeGeoJSONSource[] = [];

  data: unknown;
  setDataCalls: unknown[] = [];

  constructor(spec: Record<string, unknown>) {
    this.data = spec.data;
    FakeGeoJSONSource.instances.push(this);
  }

  setData(data: unknown): this {
    this.data = data;
    this.setDataCalls.push(data);
    return this;
  }
}

export class FakeMap {
  static instances: FakeMap[] = [];
  /** When set, the next construction throws this error (e.g. no WebGL). */
  static failWith: Error | null = null;

  /** Layer ids the loaded basemap style reports, in order. */
  static styleLayerIds: string[] = ["background", "water", "building", "label_country"];

  readonly options: Record<string, unknown>;
  private handlers = new Map<string, Handler[]>();
  removed = false;
  sources = new Map<string, unknown>();
  addedLayers: { layer: { id: string }; before: string | undefined }[] = [];
  layoutCalls: { id: string; name: string; value: unknown }[] = [];
  paintCalls: { id: string; name: string; value: unknown }[] = [];
  terrain: unknown;
  sky: unknown;
  projection: unknown;
  callOrder: string[] = [];
  flyToCalls: FakeFlyToOptions[] = [];

  constructor(options: Record<string, unknown>) {
    const err = FakeMap.failWith;
    FakeMap.failWith = null;
    if (err) throw err;
    this.options = options;
    FakeMap.instances.push(this);
  }

  on(type: string, handler: Handler): this {
    const list = this.handlers.get(type) ?? [];
    list.push(handler);
    this.handlers.set(type, list);
    return this;
  }

  once(type: string, handler: Handler): this {
    const wrapped: Handler = (event) => {
      this.off(type, wrapped);
      handler(event);
    };
    return this.on(type, wrapped);
  }

  off(type: string, handler: Handler): this {
    const list = this.handlers.get(type) ?? [];
    this.handlers.set(
      type,
      list.filter((h) => h !== handler)
    );
    return this;
  }

  controls: unknown[] = [];

  /** MapLibre zooms on double-click by default; a screen that reowns the gesture disables this. */
  readonly doubleClickZoom = new FakeDoubleClickZoom();

  addControl(control: unknown): this {
    this.controls.push(control);
    return this;
  }

  removeControl(control: unknown): this {
    this.controls = this.controls.filter((c) => c !== control);
    return this;
  }

  /** The canvas the cursor goes on; a real element so its style can be read back. */
  readonly canvas = document.createElement("canvas");

  getCanvas(): HTMLCanvasElement {
    return this.canvas;
  }

  removedLayers: string[] = [];
  removedSources: string[] = [];

  addSource(id: string, source: unknown): this {
    // A geojson spec comes back from `getSource` as a source object with `setData`.
    const isGeojson =
      typeof source === "object" &&
      source !== null &&
      (source as { type?: unknown }).type === "geojson";
    this.sources.set(
      id,
      isGeojson ? new FakeGeoJSONSource(source as Record<string, unknown>) : source
    );
    this.callOrder.push("addSource");
    return this;
  }

  getSource(id: string): unknown {
    return this.sources.get(id);
  }

  removeSource(id: string): this {
    this.removedSources.push(id);
    this.sources.delete(id);
    return this;
  }

  getLayer(id: string): { id: string } | undefined {
    return this.layerOrder.includes(id) ? { id } : undefined;
  }

  removeLayer(id: string): this {
    this.removedLayers.push(id);
    this.layerOrder = this.layerOrder.filter((layerId) => layerId !== id);
    return this;
  }

  /**
   * The style's layer ids in draw order. MapLibre inserts *immediately before* `before`, so
   * a fake that only records the call order cannot tell a right anchor from a wrong one.
   */
  layerOrder: string[] = [...FakeMap.styleLayerIds];

  addLayer(layer: { id: string }, before?: string): this {
    this.addedLayers.push({ layer, before });
    const at = before === undefined ? -1 : this.layerOrder.indexOf(before);
    if (at === -1) this.layerOrder.push(layer.id);
    else this.layerOrder.splice(at, 0, layer.id);
    return this;
  }

  getStyle(): { layers: { id: string }[] } {
    return { layers: FakeMap.styleLayerIds.map((id) => ({ id })) };
  }

  setLayoutProperty(id: string, name: string, value: unknown): this {
    this.layoutCalls.push({ id, name, value });
    return this;
  }

  setPaintProperty(id: string, name: string, value: unknown): this {
    this.paintCalls.push({ id, name, value });
    return this;
  }

  /** Camera the fake reports back; overlays read the zoom and centre from it. */
  camera = { lng: -70.6693, lat: -33.4489, zoom: 6.2345, pitch: 45.4, bearing: 12.6 };

  /** Listeners still attached for an event, to prove the cleanup detached them. */
  listenerCount(type: string): number {
    return (this.handlers.get(type) ?? []).length;
  }

  /** What `queryRenderedFeatures` will answer; set it per test. */
  rendered: { layer: { id: string }; properties: Record<string, unknown> }[] = [];

  queryRenderedFeatures(): { layer: { id: string }; properties: Record<string, unknown> }[] {
    return this.rendered;
  }

  getCenter(): { lng: number; lat: number } {
    return { lng: this.camera.lng, lat: this.camera.lat };
  }

  getZoom(): number {
    return this.camera.zoom;
  }

  /**
   * What `queryTerrainElevation` answers, in metres (exaggeration included, like MapLibre).
   * `null` is MapLibre's answer with no terrain; set it per test.
   */
  terrainElevation: number | null = null;

  queryTerrainElevation(): number | null {
    return this.terrainElevation;
  }

  getPitch(): number {
    return this.camera.pitch;
  }

  getBearing(): number {
    return this.camera.bearing;
  }

  setTerrain(terrain: unknown): this {
    this.terrain = terrain;
    return this;
  }

  setSky(sky: unknown): this {
    this.sky = sky;
    return this;
  }

  setProjection(projection: unknown): this {
    this.projection = projection;
    return this;
  }

  /**
   * Deterministic stand-in for the real projection: a web-mercator-shaped formula against
   * the fake's camera, so a test that moves the map sees a projected element move too.
   */
  project(lngLat: { lng: number; lat: number }): { x: number; y: number } {
    const scale = 100 * 2 ** (this.camera.zoom - 7);
    return {
      x: Math.round((lngLat.lng - this.camera.lng) * scale + 512),
      y: Math.round((this.camera.lat - lngLat.lat) * scale + 384),
    };
  }

  /** Immediate camera move, like the real method: it fires "move", then "moveend". */
  jumpTo(options: { center?: { lng: number; lat: number }; zoom?: number }): this {
    if (options.center !== undefined) {
      this.camera.lng = options.center.lng;
      this.camera.lat = options.center.lat;
    }
    if (options.zoom !== undefined) this.camera.zoom = options.zoom;
    this.emit("move");
    this.emit("moveend");
    return this;
  }

  fitBoundsCalls: FakeFitBoundsCall[] = [];

  fitBounds(bounds?: unknown, options?: unknown): this {
    // Real MapLibre converts the corners through `LngLat.convert` and throws on garbage —
    // `Invalid LngLat object: (NaN, NaN)` killed a consulta in production (HIF-159) while
    // jsdom stayed green. The fake validates the same way or drawing bugs stay invisible.
    assertValidBounds(bounds);
    this.callOrder.push("fitBounds");
    this.fitBoundsCalls.push({ bounds, options });
    this.emit("moveend");
    return this;
  }

  flyTo(options: FakeFlyToOptions): this {
    this.callOrder.push("flyTo");
    this.flyToCalls.push(options);
    this.emit("moveend");
    return this;
  }

  remove(): void {
    this.removed = true;
  }

  emit(type: string, event?: unknown): void {
    for (const handler of [...(this.handlers.get(type) ?? [])]) handler(event);
  }
}

export class FakeLngLat {
  constructor(
    readonly lng: number,
    readonly lat: number
  ) {}
}

/**
 * The corners of a `fitBounds` call, checked the way real MapLibre's `LngLat` constructor
 * checks them: finite numbers, latitude within ±90 (longitude wraps, so it is unbounded).
 * Messages mirror MapLibre's own so failures read like the real thing.
 */
function assertValidLngLat(lng: unknown, lat: unknown): void {
  if (
    typeof lng !== "number" ||
    typeof lat !== "number" ||
    Number.isNaN(lng) ||
    Number.isNaN(lat)
  ) {
    throw new Error(`Invalid LngLat object: (${String(lng)}, ${String(lat)})`);
  }
  if (lat > 90 || lat < -90) {
    throw new Error("Invalid LngLat latitude value: must be between -90 and 90");
  }
}

function assertValidBounds(bounds: unknown): void {
  if (!Array.isArray(bounds)) throw new Error("Invalid LngLatBounds object");
  for (const corner of bounds) {
    if (!Array.isArray(corner) || corner.length !== 2)
      throw new Error("Invalid LngLatBounds object");
    assertValidLngLat(corner[0], corner[1]);
  }
}

/** The map's built-in double-click zoom handler; a screen can disable it to reown the gesture. */
export class FakeDoubleClickZoom {
  disabled = false;

  disable(): void {
    this.disabled = true;
  }

  enable(): void {
    this.disabled = false;
  }
}

/** A point marker on the map: where it sits, which map it is on, whether it was removed. */
export class FakeMarker {
  static instances: FakeMarker[] = [];

  lngLat: { lng: number; lat: number } | null = null;
  addedTo: unknown = null;
  removed = false;

  constructor(readonly options: Record<string, unknown> = {}) {
    FakeMarker.instances.push(this);
  }

  setLngLat(lngLat: { lng: number; lat: number }): this {
    this.lngLat = lngLat;
    return this;
  }

  addTo(map: unknown): this {
    this.addedTo = map;
    return this;
  }

  remove(): void {
    this.removed = true;
  }
}

export class FakeNavigationControl {
  constructor(readonly options: Record<string, unknown>) {}
}

/** Every map the component has built, newest last. Reset it in `beforeEach`. */
export const instances = FakeMap.instances;

/**
 * deck.gl's `MapLibreOverlay` without WebGL: it keeps the props it is handed, so a test reads
 * the deck.gl layers an overlay would draw. Mock `@deck.gl/maplibre` with it.
 */
export class FakeMapLibreOverlay {
  static instances: FakeMapLibreOverlay[] = [];

  props: Record<string, unknown>;
  setPropsCalls = 0;

  constructor(props: Record<string, unknown> = {}) {
    this.props = { ...props };
    FakeMapLibreOverlay.instances.push(this);
  }

  setProps(props: Record<string, unknown>): void {
    this.props = { ...this.props, ...props };
    this.setPropsCalls += 1;
  }

  /** The deck.gl layers the overlay currently draws. */
  get layers(): unknown[] {
    const layers = this.props.layers;
    return Array.isArray(layers) ? (layers as unknown[]) : [];
  }
}
