import { useEffect, useState } from "react";

import type { Health } from "@/api/client";

type State =
  { kind: "loading" } | { kind: "error"; message: string } | { kind: "ready"; health: Health };

interface Props {
  load: () => Promise<Health>;
}

// Shows whether this app's API, and the database behind it, can be reached.
export function HealthStatus({ load }: Props) {
  const [state, setState] = useState<State>({ kind: "loading" });

  useEffect(() => {
    let live = true;
    load().then(
      (health) => {
        if (live) setState({ kind: "ready", health });
      },
      (err: unknown) => {
        if (live)
          setState({ kind: "error", message: err instanceof Error ? err.message : "Error" });
      }
    );
    return () => {
      live = false;
    };
  }, [load]);

  switch (state.kind) {
    case "loading":
      return <p>Loading…</p>;
    case "error":
      return <p role="alert">{state.message}</p>;
    case "ready":
      return (
        <p>
          API {state.health.status} · database {state.health.database}
        </p>
      );
  }
}
