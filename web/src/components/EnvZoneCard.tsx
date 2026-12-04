import type { EnvZonePick } from "@/map/envLayers";

/**
 * What the clicked zone is, and the facts the capture kept about it — for a saturated zone,
 * which pollutant and the decree that declared it.
 */
export function EnvZoneCard({ zone, onClose }: { zone: EnvZonePick; onClose: () => void }) {
  return (
    <div className="chile-map__zone-card" data-testid="zone-card">
      <button type="button" className="chile-map__zone-close" onClick={onClose} aria-label="Cerrar">
        ×
      </button>
      <p className="chile-map__zone-kind">{zone.label}</p>
      <h2>{zone.name || "Sin nombre"}</h2>
      <dl>
        {zone.details.map(([key, value]) => (
          <div key={key}>
            <dt>{key}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
      <p className="chile-map__zone-source">{zone.source}</p>
    </div>
  );
}
