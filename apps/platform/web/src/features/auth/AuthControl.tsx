import { Badge, Button, Spinner } from "@hif/web/ui";
import type { ReactNode } from "react";

import { type Session, signIn, signOut, useSession } from "./data";

/** Who is signed in, at the end of the top bar, with the button to sign in or out (ADR-0029). */
export function AuthControl() {
  const query = useSession();
  if (query.isPending) return <Spinner />;
  if (query.isError) return <Badge tone="danger">Sesión no disponible</Badge>;
  return <SessionView session={query.data} />;
}

function SessionView({ session }: { session: Session }) {
  switch (session.kind) {
    case "disabled":
      return <Badge>Solo lectura</Badge>;
    case "dev":
      return (
        <Badge tone="warning" dot>
          dev · {session.email}
        </Badge>
      );
    case "signInFailed":
    case "signedOut":
      return (
        <>
          {session.kind === "signInFailed" && (
            <Badge tone="danger">
              <span title={session.message}>No se pudo iniciar sesión</span>
            </Badge>
          )}
          <Button size="sm" variant="primary" onClick={() => void signIn(session.config)}>
            Iniciar sesión
          </Button>
        </>
      );
    case "signedIn":
      return (
        <>
          <Badge tone="success" dot>
            {session.email}
          </Badge>
          <Button
            size="sm"
            variant="ghost"
            onClick={() => {
              signOut(session.config);
            }}
          >
            Cerrar sesión
          </Button>
        </>
      );
  }
}

/** Renders its children only for a signed-in user (or the dev user): the bell, for one. */
export function SignedIn({ children }: { children: ReactNode }) {
  const query = useSession();
  const kind = query.data?.kind;
  return kind === "signedIn" || kind === "dev" ? children : null;
}
