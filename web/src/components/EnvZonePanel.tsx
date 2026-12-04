import { ENV_LAYER_STYLES, type EnvLayerKey } from "@/map/envLayers";

/** The per-layer toggles for the environmental zones drawn over the terrain. */
export function EnvZonePanel({
  active,
  onToggle,
}: {
  active: ReadonlySet<EnvLayerKey>;
  onToggle: (key: EnvLayerKey) => void;
}) {
  return (
    <fieldset className="chile-map__zones">
      <legend>Zonas</legend>
      {ENV_LAYER_STYLES.map((style) => (
        <label key={style.key}>
          <input
            type="checkbox"
            checked={active.has(style.key)}
            onChange={() => {
              onToggle(style.key);
            }}
          />
          <span className="swatch" style={{ background: style.fill }} aria-hidden="true" />
          {style.label}
        </label>
      ))}
    </fieldset>
  );
}
