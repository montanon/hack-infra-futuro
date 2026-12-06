import { Badge, Card, Eyebrow, Grid, Heading, Stack, Text } from "@hif/web/ui";
import { AUDIENCES } from "./audiences";
import { Triad } from "./Triad";
import "./landing.css";

// The front page: what the platform is, and the three parties it serves (the triad). Go Vocal's
// layout: a lilac hero with one cherry line, a light display headline, then the content.

const PROMISES = [
  { title: "Datos públicos del SEIA", text: "Los expedientes reales, consultados solo para leer." },
  { title: "Un agente que cita", text: "Cada afirmación lleva la fuente que la respalda." },
  { title: "Días por etapa", text: "Cuánto tomó cada paso, incluidas las rondas repetidas." },
];

function Hero() {
  return (
    <section className="landing-hero" aria-labelledby="landing-title">
      <svg
        className="landing-hero__line"
        viewBox="0 0 1200 400"
        preserveAspectRatio="none"
        aria-hidden="true"
      >
        <path d="M-20 360 C 200 380, 400 398, 640 392 S 1000 360, 1220 250" />
      </svg>
      <Stack gap={6} align="center" className="landing-hero__content">
        <Eyebrow>Evaluación ambiental · SEIA</Eyebrow>
        <Heading level={1} size="display" id="landing-title">
          Un mismo proyecto, <em>tres miradas</em>, una sola plataforma
        </Heading>
        <Text size="lg" prose>
          Las empresas que presentan proyectos, los equipos del Estado que los evalúan y la
          ciudadanía que vive cerca trabajan sobre el mismo expediente, con un agente que conoce el
          SEIA.
        </Text>
        <Stack direction="row" gap={3} justify="center">
          <a className="hif-button" data-variant="primary" data-size="lg" href="?screen=mapa">
            <span>Explorar el mapa</span>
          </a>
          <a className="hif-button" data-variant="secondary" data-size="lg" href="#triada">
            <span>Para quién es</span>
          </a>
        </Stack>
      </Stack>
    </section>
  );
}

function Audiences() {
  return (
    <section id="triada" className="landing-section" aria-labelledby="triada-title">
      <Stack gap={2} align="center">
        <Eyebrow>La tríada</Eyebrow>
        <Heading level={2} size="xl" id="triada-title" className="landing-center">
          Tres actores, <em>un expediente</em>
        </Heading>
        <Text tone="muted" prose className="landing-center">
          Cada evaluación ambiental tiene tres partes. Hoy cada una ve una versión distinta del
          proyecto; aquí las tres miran lo mismo.
        </Text>
      </Stack>
      <Triad />
      <Grid min="var(--size-grid-min)" gap={6}>
        {AUDIENCES.map((a) => (
          <Card
            key={a.id}
            id={a.id}
            className="landing-audience"
            title={a.name}
            description={a.role}
            actions={<Badge tone="brand">{a.number}</Badge>}
          >
            <Stack gap={3}>
              <p className="landing-audience__moment">{a.moment}</p>
              <Text>{a.summary}</Text>
              <ul className="landing-audience__points">
                {a.points.map((point) => (
                  <li key={point}>{point}</li>
                ))}
              </ul>
            </Stack>
          </Card>
        ))}
      </Grid>
    </section>
  );
}

export function LandingScreen() {
  return (
    <div className="landing">
      <Hero />
      <Audiences />
      <section className="landing-section" aria-labelledby="promesas-title">
        <Heading level={2} size="lg" id="promesas-title" className="landing-center">
          Lo que comparten las tres
        </Heading>
        <Grid min="var(--size-grid-min)" gap={4}>
          {PROMISES.map((p) => (
            <div key={p.title} className="landing-promise">
              <Heading level={3} size="md">
                {p.title}
              </Heading>
              <Text tone="muted">{p.text}</Text>
            </div>
          ))}
        </Grid>
        <Text size="sm" tone="muted" className="landing-center">
          Prototipo construido en Hack Infra Futuro 2026. No envía nada al SEIA.
        </Text>
      </section>
    </div>
  );
}
