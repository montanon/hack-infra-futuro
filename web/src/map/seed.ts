import { COMUNAS } from "@/map/comunas";

// SEIA vocabulary (e-SEIA search form, see corpus seia/systems-and-data.md — confidence
// `official`): `projectStatus[]` and `sectores_economicos[]` option subsets.
// The statuses a real expediente can hold, not just the four the seed produces: the capture
// (ICK-23) returns all of them, so the type and the colour map have to cover them.
export type ProjectStatus =
  | "Aprobado"
  | "En Calificación"
  | "Rechazado"
  | "Desistido"
  | "No Admitido a Tramitación"
  | "No calificado"
  | "Caducado"
  | "Abandonado"
  | "Revocado"
  | "Renuncia RCA"
  | "En Admisión";

export type ProjectSector =
  | "Energía"
  | "Minería"
  | "Inmobiliarios"
  | "Saneamiento Ambiental"
  | "Infraestructura de Transporte"
  | "Infraestructura Hidráulica";

export type ProjectPresentation = "DIA" | "EIA";

export interface Project {
  id: number;
  name: string;
  comuna: string;
  /** [longitude, latitude] — deck.gl positions are lon/lat. */
  position: [number, number];
  status: ProjectStatus;
  sector: ProjectSector;
  presentation: ProjectPresentation;
  year: number;
}

export const PROJECT_SEED = 20261205;
export const PROJECT_COUNT = 300;
export const YEAR_MIN = 2012;
export const YEAR_MAX = 2025;

const SECTORS: readonly ProjectSector[] = [
  "Energía",
  "Minería",
  "Inmobiliarios",
  "Saneamiento Ambiental",
  "Infraestructura de Transporte",
  "Infraestructura Hidráulica",
];

const STATUS_WEIGHTS: readonly (readonly [ProjectStatus, number])[] = [
  ["Aprobado", 0.45],
  ["En Calificación", 0.3],
  ["Rechazado", 0.15],
  ["Desistido", 0.1],
];

const SECTOR_NAMES: Record<ProjectSector, readonly string[]> = {
  Energía: ["Parque Eólico", "Planta Solar", "Central Hidroeléctrica", "Línea de Transmisión"],
  Minería: ["Mina", "Proyecto Minero", "Planta de Procesamiento", "Expansión Mina"],
  Inmobiliarios: [
    "Condominio",
    "Proyecto Inmobiliario",
    "Barrio Planificado",
    "Edificio Habitacional",
  ],
  "Saneamiento Ambiental": [
    "Planta de Tratamiento",
    "Relleno Sanitario",
    "Planta Desaladora",
    "Planta de Valorización",
  ],
  "Infraestructura de Transporte": [
    "Variante",
    "Mejoramiento Vial",
    "Terminal Portuario",
    "Bypass",
  ],
  "Infraestructura Hidráulica": ["Embalse", "Canal de Riego", "Obra de Captación", "Acueducto"],
};

const NAME_SUFFIXES: readonly string[] = [
  "",
  " Norte",
  " Sur",
  " Oriente",
  " Poniente",
  " II",
  " III",
];

/** Deterministic PRNG (mulberry32) — tiny, seedable, good enough for fake data. */
export function mulberry32(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function pick<T>(items: readonly T[], rand: () => number): T {
  const item = items[Math.floor(rand() * items.length)];
  if (item === undefined) throw new Error("pick: items must not be empty");
  return item;
}

function pickWeighted<T>(entries: readonly (readonly [T, number])[], rand: () => number): T {
  const total = entries.reduce((acc, [, weight]) => acc + weight, 0);
  let roll = rand() * total;
  for (const [value, weight] of entries) {
    roll -= weight;
    if (roll < 0) return value;
  }
  const last = entries[entries.length - 1];
  if (last === undefined) throw new Error("pickWeighted: entries must not be empty");
  return last[0];
}

/**
 * Deterministic generator: the same `seed` always yields the same projects, in the same
 * order. Positions jitter around real comuna centroids so the map looks like a real
 * distribution of SEIA projects.
 */
export function generateProjects(count = PROJECT_COUNT, seed = PROJECT_SEED): Project[] {
  const rand = mulberry32(seed);
  return Array.from({ length: count }, (_, i) => {
    const comuna = pick(COMUNAS, rand);
    const sector = pick(SECTORS, rand);
    return {
      id: i + 1,
      name: `${pick(SECTOR_NAMES[sector], rand)} ${comuna.name}${pick(NAME_SUFFIXES, rand)}`,
      comuna: comuna.name,
      position: [comuna.lon + (rand() - 0.5) * 0.35, comuna.lat + (rand() - 0.5) * 0.25],
      status: pickWeighted(STATUS_WEIGHTS, rand),
      sector,
      presentation: rand() < 0.8 ? "DIA" : "EIA",
      year: YEAR_MIN + Math.floor(rand() * (YEAR_MAX - YEAR_MIN + 1)),
    };
  });
}
