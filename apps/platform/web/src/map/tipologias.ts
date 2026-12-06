/**
 * The SEIA tipología catalog (HIF-133): the single source the similares consulta's combobox
 * offers. A tipología is chosen in natural language here; the API keeps receiving the letter
 * (`letraTipologia`), so the contract does not change.
 *
 * Provenance and rules of this list:
 * - Letters are exactly the `LETRA_TIPOLOGIA` values of the SEIA inventory snapshot
 *   (`data/seed/seia/proyectos_seia.csv`, documented in `docs/data/seia-seed.md` and the
 *   corpus `seia/entry.md`): exact-match scoring compares these strings, so spelling matters
 *   (`c.` keeps its dot). The upstream e-SEIA ships two list versions whose names differ for
 *   the same letter; the names below are concise natural-language curation, not upstream text.
 * - Excluded: `t.` and `u.`, which the upstream system uses for entry routes ("Ingreso
 *   voluntario", subsoil concessions), not project types — and `t` is reserved for
 *   desalination plants from 2027-11-13 (Ley 21.813, corpus `seia/reforms.md`). Also the four
 *   stray bare-letter rows `f.`/`g.`/`i.`/`l.` (one inventory row each; their categories are
 *   covered by the subletters).
 * - Included though absent from the snapshot, for completeness of the official catalog
 *   (Ley 19.300 art. 10 / RSEIA art. 3): `f.2` vías de navegación and `q.` aplicación masiva
 *   de productos químicos.
 * - `ñ.6`/`ñ.7` follow RSEIA art. 3 (DS 40/2012 MMA, consolidated text, LeyChile idNorma
 *   1053563, verified 2026-12-06): ñ.6 is the production, storage, disposal or reuse of
 *   radioactive substances; ñ.7 is their overland transport. The snapshot's own rows say
 *   otherwise — list 1 puts radioactive production at `ñ.2` and labels both `ñ.6` and `ñ.7`
 *   "Transporte por medios terrestres de sustancias radiactivas/radioactivas" (5 and 2 rows):
 *   the two-list trap of corpus `seia/tipologia-lists.md`. The letters are what the API
 *   compares, so they stay exactly as upstream records them.
 * - `x.1` is a project addition: data centers have no official entry tipología — they enter
 *   case by case, usually via ñ.3 (SEA technical document for data centers,
 *   https://www.sea.gob.cl/sites/default/files/imce/archivos/2026/01/20/DT_Datacenter.pdf;
 *   corpus `seia/benchmark-cases.md`) — but the similares demo subjects are data centers, so
 *   the catalog names them explicitly.
 */

export interface Tipologia {
  /** The letter exactly as the SEIA inventory records it; this is what the API takes. */
  letra: string;
  /** The natural-language name the combobox shows. */
  nombre: string;
}

export function tipologiaLabel(tipologia: Tipologia): string {
  return `${tipologia.letra} — ${tipologia.nombre}`;
}

export const TIPOLOGIAS: readonly Tipologia[] = [
  { letra: "a.1", nombre: "Presas y embalses" },
  { letra: "a.2", nombre: "Drenaje o desecación" },
  { letra: "a.3", nombre: "Dragado" },
  { letra: "a.4", nombre: "Defensa o alteración de cuerpos o cursos de agua continentales" },
  { letra: "a.5", nombre: "Acueductos" },
  { letra: "a.6", nombre: "Sifones" },
  { letra: "a.7", nombre: "Acueductos" },
  { letra: "b.1", nombre: "Líneas de transmisión eléctrica de alto voltaje" },
  { letra: "b.2", nombre: "Subestaciones eléctricas" },
  { letra: "c.", nombre: "Centrales generadoras de energía mayores a 3 MW" },
  { letra: "d.", nombre: "Reactores y establecimientos nucleares e instalaciones relacionadas" },
  { letra: "e.1", nombre: "Aeropuertos" },
  { letra: "e.2", nombre: "Terminales de buses" },
  { letra: "e.3", nombre: "Terminales de camiones" },
  { letra: "e.4", nombre: "Terminales de ferrocarriles" },
  { letra: "e.5", nombre: "Vías férreas" },
  { letra: "e.6", nombre: "Estaciones de servicio" },
  { letra: "e.7", nombre: "Autopistas" },
  { letra: "e.8", nombre: "Caminos públicos que pueden afectar áreas protegidas" },
  { letra: "f.1", nombre: "Puertos" },
  { letra: "f.2", nombre: "Vías de navegación" },
  { letra: "f.3", nombre: "Astilleros" },
  { letra: "f.4", nombre: "Terminales marítimos" },
  { letra: "g.1", nombre: "Desarrollo urbano: conjuntos habitacionales y urbanización" },
  {
    letra: "g.2",
    nombre: "Proyectos de equipamiento (salud, educación, cultura, deporte, comercio o servicios)",
  },
  { letra: "g.3", nombre: "Urbanizaciones o loteos con destino industrial" },
  { letra: "g.4", nombre: "Proyectos de desarrollo turístico" },
  { letra: "h.1", nombre: "Proyectos inmobiliarios en zonas latentes o saturadas" },
  { letra: "h.2", nombre: "Proyectos industriales en zonas latentes o saturadas" },
  { letra: "h.3", nombre: "Plan regional de desarrollo urbano" },
  { letra: "h.4", nombre: "Plan intercomunal" },
  { letra: "h.5", nombre: "Plan regulador comunal" },
  { letra: "h.6", nombre: "Plan seccional" },
  { letra: "i.1", nombre: "Explotación minera sobre 5.000 ton/mes" },
  { letra: "i.2", nombre: "Prospecciones y exploraciones mineras" },
  { letra: "i.3", nombre: "Disposición de residuos y estériles mineros" },
  { letra: "i.4", nombre: "Desarrollo minero de petróleo y gas" },
  { letra: "i.5", nombre: "Extracción de áridos y greda" },
  { letra: "j.1", nombre: "Oleoductos" },
  { letra: "j.2", nombre: "Gasoductos" },
  { letra: "j.3", nombre: "Ductos mineros" },
  { letra: "j.4", nombre: "Otros ductos análogos" },
  { letra: "k.1", nombre: "Instalaciones fabriles sobre 2.000 kVA" },
  { letra: "k.2", nombre: "Instalaciones fabriles de curtiembres" },
  { letra: "l.1", nombre: "Agroindustria: limpieza, clasificación y transformación de productos" },
  { letra: "l.2", nombre: "Mataderos" },
  { letra: "l.3", nombre: "Planteles y establos de crianza, lechería o engorda de animales" },
  { letra: "l.4", nombre: "Planteles y establos avícolas" },
  { letra: "l.5", nombre: "Crianza y engorda de otros animales a escala industrial" },
  { letra: "m.1", nombre: "Explotación forestal en suelos frágiles o bosque nativo" },
  { letra: "m.2", nombre: "Plantas astilladoras" },
  { letra: "m.3", nombre: "Aserraderos y plantas elaboradoras de madera" },
  { letra: "m.4", nombre: "Industrias de celulosa, pasta de papel y papel" },
  { letra: "n.1", nombre: "Producción de macroalgas" },
  { letra: "n.2", nombre: "Cultivo de moluscos filtradores u otras especies filtradoras" },
  { letra: "n.3", nombre: "Cultivo intensivo de peces, crustáceos y moluscos no filtradores" },
  { letra: "n.4", nombre: "Cultivo en ríos o lagos" },
  { letra: "n.5", nombre: "Engorda de peces y cultivo de microalgas o juveniles" },
  { letra: "n.6", nombre: "Plantas procesadoras de recursos hidrobiológicos" },
  { letra: "n.7", nombre: "Explotación intensiva de recursos hidrobiológicos" },
  { letra: "o.1", nombre: "Alcantarillado de aguas servidas" },
  { letra: "o.2", nombre: "Alcantarillado o evacuación de aguas lluvias" },
  { letra: "o.3", nombre: "Sistemas de agua potable" },
  { letra: "o.4", nombre: "Plantas de tratamiento de aguas servidas" },
  { letra: "o.5", nombre: "Rellenos sanitarios y tratamiento de residuos domiciliarios" },
  { letra: "o.6", nombre: "Emisarios submarinos" },
  { letra: "o.7", nombre: "Tratamiento o disposición de residuos industriales líquidos" },
  { letra: "o.8", nombre: "Tratamiento o disposición de residuos industriales sólidos" },
  { letra: "o.9", nombre: "Tratamiento o disposición de residuos peligrosos" },
  { letra: "o.10", nombre: "Tratamiento de residuos de establecimientos de salud" },
  { letra: "o.11", nombre: "Reparación o recuperación de terrenos contaminados" },
  { letra: "p.", nombre: "Obras en áreas protegidas" },
  { letra: "q.", nombre: "Aplicación masiva de productos químicos" },
  { letra: "r.", nombre: "Cotos de caza" },
  { letra: "s.", nombre: "Obras en humedales urbanos" },
  { letra: "ñ.1", nombre: "Producción o manejo de sustancias tóxicas" },
  { letra: "ñ.2", nombre: "Producción o manejo de sustancias explosivas" },
  { letra: "ñ.3", nombre: "Producción o almacenamiento de sustancias inflamables" },
  { letra: "ñ.4", nombre: "Producción o manejo de sustancias corrosivas o reactivas" },
  { letra: "ñ.5", nombre: "Transporte terrestre de sustancias peligrosas" },
  { letra: "ñ.6", nombre: "Producción o manejo de sustancias radiactivas" },
  { letra: "ñ.7", nombre: "Transporte terrestre de sustancias radiactivas" },
  { letra: "x.1", nombre: "Centro de almacenamiento de datos" },
];
