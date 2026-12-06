// The three parties of an environmental assessment, one per journey of the platform (Linear
// project P-HIF-5: J1 pre-evaluación, J2 evaluación, J3 observación ciudadana).

export type AudienceId = "empresas" | "gobierno" | "ciudadania";

export interface Audience {
  id: AudienceId;
  number: string;
  name: string;
  role: string;
  moment: string;
  summary: string;
  points: string[];
}

export const AUDIENCES: Audience[] = [
  {
    id: "empresas",
    number: "01",
    name: "Empresas con proyectos",
    role: "Titulares",
    moment: "Antes y durante la evaluación",
    summary: "Responde lo que te piden, sabiendo qué recibieron otros.",
    points: [
      "Las observaciones del ICSARA, para responderlas una por una.",
      "Las observaciones que recibieron proyectos parecidos, para anticiparlas.",
      "El próximo plazo de cada caso, y la Adenda con sus documentos.",
    ],
  },
  {
    id: "gobierno",
    number: "02",
    name: "Agentes de gobierno",
    role: "Evaluadores y servicios",
    moment: "Durante la evaluación",
    summary: "Avanza el expediente solo por los pasos que la ley permite.",
    points: [
      "Los pasos posibles en cada etapa, cada uno con su artículo.",
      "El ICSARA y la Adenda del titular en un mismo caso.",
      "La misma vista que el titular: una sola versión de los hechos.",
    ],
  },
  {
    id: "ciudadania",
    number: "03",
    name: "Ciudadanía",
    role: "Vecinas, vecinos y organizaciones",
    moment: "En tu territorio",
    summary: "Entiende qué se quiere construir cerca de ti, y opina con base.",
    points: [
      "Los proyectos de tu comuna en un mapa.",
      "En qué etapa está el proyecto y qué ya pasó.",
      "Observaciones, mientras la participación ciudadana está abierta.",
    ],
  },
];

/** What flows between each pair of parties: the sides of the triad. */
export const LINKS: { from: AudienceId; to: AudienceId; label: string }[] = [
  { from: "empresas", to: "gobierno", label: "Ingreso y observaciones" },
  { from: "gobierno", to: "ciudadania", label: "Participación ciudadana" },
  { from: "ciudadania", to: "empresas", label: "Transparencia del proyecto" },
];
