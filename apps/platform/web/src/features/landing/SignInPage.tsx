import {
  Badge,
  Button,
  Card,
  Eyebrow,
  Grid,
  Heading,
  Notice,
  Skeleton,
  Stack,
  Text,
  TextInput,
} from "@hif/web/ui";
import { type SyntheticEvent, useId, useState } from "react";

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
  | { kind: "pickRole" } // demo mode (dev sign-in): no role picked yet
  | { kind: "signedIn"; email: string }; // signed in with a role: on the way to their home

/** The demo card's order: the citizen first, as the demo tells it. */
const DEMO_ROLES: readonly SignInRole[] = ["vecino", "titular", "evaluador"];

interface Props {
  status: SignInStatus;
  /** Continues to the secure sign-in page, with the email typed (may be empty). */
  onSignIn: (email: string) => void;
  onRetry: () => void;
  /** Demo mode only: enters as a role without an account. */
  onDemo?: (role: SignInRole) => void;
}

/** What the account card says above its form, or in place of it. */
function AccountNotice({ status, onRetry }: Pick<Props, "status" | "onRetry">) {
  switch (status.kind) {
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
    case "failed":
      return (
        <Notice tone="danger" title="No se pudo iniciar sesión">
          {status.message}
        </Notice>
      );
    case "loading":
    case "signedOut":
    case "pickRole":
    case "signedIn":
      return null;
  }
}

/** The email form: the password itself is asked on Cognito's own page. */
function AccountForm({ onSignIn, ready }: { onSignIn: (email: string) => void; ready: boolean }) {
  const [email, setEmail] = useState("");
  const submit = (event: SyntheticEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (ready) onSignIn(email.trim());
  };
  return (
    <form onSubmit={submit}>
      <Stack gap={3}>
        <TextInput
          label="Correo"
          type="email"
          name="email"
          autoComplete="email"
          placeholder="tu@correo.cl"
          value={email}
          onChange={(event) => {
            setEmail(event.target.value);
          }}
        />
        <Button type="submit" variant="primary" disabled={!ready}>
          Continuar
        </Button>
        {ready ? (
          <Text tone="muted">Te pediremos tu contraseña en la página segura de ingreso.</Text>
        ) : (
          <Text tone="muted">
            El ingreso con cuenta no está activo en este entorno; usa el modo demo.
          </Text>
        )}
      </Stack>
    </form>
  );
}

function AccountCard({ status, onSignIn, onRetry }: Omit<Props, "onDemo">) {
  const titleId = useId();
  const withForm =
    status.kind === "signedOut" || status.kind === "failed" || status.kind === "pickRole";
  return (
    <Card title={<span id={titleId}>Ingresa a tu espacio</span>} aria-labelledby={titleId}>
      <Stack gap={4}>
        <AccountNotice status={status} onRetry={onRetry} />
        {withForm && (
          <>
            <AccountForm onSignIn={onSignIn} ready={status.kind !== "pickRole"} />
            <Text tone="muted">¿No tienes cuenta? Pídela a quien administra la plataforma.</Text>
          </>
        )}
      </Stack>
    </Card>
  );
}

function DemoCard({ onDemo }: { onDemo: (role: SignInRole) => void }) {
  const titleId = useId();
  return (
    <Card
      title={<span id={titleId}>Modo demo</span>}
      aria-labelledby={titleId}
      actions={<Badge tone="warning">DEMO</Badge>}
    >
      <Stack gap={4}>
        <Text tone="muted">
          Entra sin cuenta para recorrer la plataforma con datos reales del SEIA.
        </Text>
        <Stack gap={2}>
          {DEMO_ROLES.map((role) => (
            <Button
              key={role}
              onClick={() => {
                onDemo(role);
              }}
            >
              Entrar como {role}
            </Button>
          ))}
        </Stack>
        <Text tone="muted">Nada de lo que hagas aquí afecta un expediente real.</Text>
      </Stack>
    </Card>
  );
}

/** The way in: an account card and, in demo mode, a separate demo card. */
export function SignInPage({ status, onSignIn, onRetry, onDemo }: Props) {
  if (status.kind === "signedIn") {
    const hello = status.email === "" ? "Hola de nuevo." : `Hola de nuevo, ${status.email}.`;
    return (
      <section className="landing-hero" aria-labelledby="ingresar-title">
        <Stack gap={4} align="center" className="landing-hero__content">
          <Eyebrow>Ingresar</Eyebrow>
          <Heading level={1} size="lg" id="ingresar-title">
            <span role="status">{`${hello} Abriendo tu espacio…`}</span>
          </Heading>
        </Stack>
      </section>
    );
  }
  return (
    <div className="landing">
      <Stack gap={6}>
        <Stack gap={2}>
          <Eyebrow>Ingresar</Eyebrow>
          <Heading level={1} size="xl" id="ingresar-title">
            Entra con tu cuenta y ve el expediente <em>desde tu rol</em>
          </Heading>
        </Stack>
        {status.kind === "loading" ? (
          <Skeleton lines={2} label="Revisando tu sesión" />
        ) : (
          <Grid min="var(--size-grid-min)" gap={6}>
            <AccountCard status={status} onSignIn={onSignIn} onRetry={onRetry} />
            {onDemo !== undefined && <DemoCard onDemo={onDemo} />}
          </Grid>
        )}
      </Stack>
    </div>
  );
}
