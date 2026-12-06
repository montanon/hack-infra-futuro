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
    moment: "Antes de ingresar",
    summary: "Llega a la evaluación sabiendo qué te van a pedir.",
    points: [
      "Qué exigencias le aplican a tu proyecto, antes de ingresarlo.",
      "Las observaciones que recibieron proyectos parecidos, para anticiparlas.",
      "Los días que toma cada etapa del proceso.",
    ],
  },
  {
    id: "gobierno",
    number: "02",
    name: "Agentes de gobierno",
    role: "Evaluadores y servicios",
    moment: "Durante la evaluación",
    summary: "Revisa el expediente con un agente que no se salta nada.",
    points: [
      "Inconsistencias y faltas de información señaladas en el expediente.",
      "Borradores de observaciones, cada uno con su fuente.",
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
      "El expediente explicado en lenguaje simple.",
      "Observaciones con fundamento técnico, dentro del plazo de participación.",
    ],
  },
];

/** What flows between each pair of parties: the sides of the triad. */
export const LINKS: { from: AudienceId; to: AudienceId; label: string }[] = [
  { from: "empresas", to: "gobierno", label: "Ingreso y observaciones" },
  { from: "gobierno", to: "ciudadania", label: "Participación ciudadana" },
  { from: "ciudadania", to: "empresas", label: "Transparencia del proyecto" },
];
