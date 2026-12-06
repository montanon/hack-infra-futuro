import { Button, Eyebrow, Grid, Heading, Notice, Skeleton, Stack, Text } from "@hif/web/ui";

import { AudienceCard } from "./AudienceCard";
import { AUDIENCES, type AudienceId } from "./audiences";
import "./landing.css";

/** The platform's three roles, as the sign-in page names them. */
export type SignInRole = "vecino" | "evaluador" | "titular";

/** Where the visitor stands with signing in. */
export type SignInStatus =
  | { kind: "loading" }
  | { kind: "unavailable" } // the session could not be read
  | { kind: "disabled" } // this deploy has no sign-in
  | { kind: "signedOut" }
  | { kind: "failed"; message: string } // Cognito sent them back without a session
  | { kind: "noRole" } // signed in, in no role group
  | { kind: "pickRole" } // development sign-in: no role picked yet (`?rol=`)
  | { kind: "signedIn" }; // signed in with a role: on the way to their home

const CARDS: readonly { role: SignInRole; audience: AudienceId; title: string; does: string }[] = [
  {
    role: "vecino",
    audience: "ciudadania",
    title: "Vecino",
    does: "Sigue los proyectos de tu territorio y participa con observaciones fundadas.",
  },
  {
    role: "evaluador",
    audience: "gobierno",
    title: "Evaluador (SEA y servicios)",
    does: "Evalúa los casos a tu cargo con cada paso respaldado por su artículo de ley.",
  },
  {
    role: "titular",
    audience: "empresas",
    title: "Titular",
    does: "Prepara y sigue la evaluación de tu proyecto, etapa por etapa.",
  },
];

interface Props {
  status: SignInStatus;
  onSignIn: () => void;
  onRetry: () => void;
  /** Development builds only: the address that enters as a role without Cognito (`?rol=`). */
  devHref?: (role: SignInRole) => string;
}

function StatusBlock({ status, onSignIn, onRetry }: Omit<Props, "devHref">) {
  switch (status.kind) {
    case "loading":
      return <Skeleton lines={2} label="Revisando tu sesión" />;
    case "unavailable":
      return (
        <Notice tone="danger" title="No pudimos revisar tu sesión">
          <p>No pudimos leer tu sesión o tu rol. Reintenta en unos segundos.</p>
          <Button size="sm" variant="ghost" onClick={onRetry}>
            Reintentar
          </Button>
        </Notice>
      );
    case "disabled":
      return (
        <Notice tone="info" title="El ingreso está desactivado en este despliegue">
          Puedes recorrer las pantallas abiertas a todos.
        </Notice>
      );
    case "noRole":
      return (
        <Notice tone="warning" title="Tu cuenta aún no tiene un rol">
          Pide a quien administra la plataforma que te agregue al grupo de vecino, evaluador o
          titular; luego vuelve a ingresar.
        </Notice>
      );
    case "pickRole":
      return <Text tone="muted">Elige un rol abajo para entrar.</Text>;
    case "signedIn":
      return <Skeleton lines={1} label="Abriendo tu inicio" />;
    case "failed":
    case "signedOut":
      return (
        <Stack gap={3} align="center">
          {status.kind === "failed" && (
            <Notice tone="danger" title="No se pudo iniciar sesión">
              {status.message}
            </Notice>
          )}
          <Button variant="primary" size="lg" onClick={onSignIn}>
            Iniciar sesión
          </Button>
        </Stack>
      );
  }
}

/** Who the platform is for, and the way in: one sign-in, then each role goes to its own home. */
export function SignInPage({ status, onSignIn, onRetry, devHref }: Props) {
  return (
    <div className="landing">
      <section className="landing-hero" aria-labelledby="ingresar-title">
        <Stack gap={6} align="center" className="landing-hero__content">
          <Eyebrow>Ingresar</Eyebrow>
          <Heading level={1} size="xl" id="ingresar-title">
            Entra con tu cuenta y ve el expediente <em>desde tu rol</em>
          </Heading>
          {/* Only the dev links on the cards pick a role; without them there is nothing to point at. */}
          {(status.kind !== "pickRole" || devHref !== undefined) && (
            <StatusBlock status={status} onSignIn={onSignIn} onRetry={onRetry} />
          )}
        </Stack>
      </section>
      <Grid min="var(--size-grid-min)" gap={6}>
        {CARDS.map((card) => {
          const audience = AUDIENCES.find((a) => a.id === card.audience);
          if (audience === undefined) return null;
          return (
            <AudienceCard key={card.role} audience={audience} title={card.title}>
              <Text tone="muted">{card.does}</Text>
              {devHref !== undefined && (
                <a
                  className="hif-button"
                  data-variant="ghost"
                  data-size="sm"
                  href={devHref(card.role)}
                >
                  <span>Entrar como {card.role} (dev)</span>
                </a>
              )}
            </AudienceCard>
          );
        })}
      </Grid>
    </div>
  );
}
