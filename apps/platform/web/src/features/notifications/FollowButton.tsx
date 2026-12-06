import { Button, Stack, Text } from "@hif/web/ui";

import { useFollow } from "./data";

/** "Seguir caso" / "Dejar de seguir": a follower hears about every step of the case. */
export function FollowButton({
  caseId,
  label = "Seguir caso",
}: {
  caseId: number;
  /** The button's words while not following, e.g. "Seguir este proyecto" for a neighbour. */
  label?: string;
}) {
  const { state, toggle } = useFollow(caseId);
  if (state.data === undefined) return null; // signed out (401) or still loading: no button
  const following = state.data;
  return (
    <Stack direction="row" gap={2} align="center">
      {toggle.isError && <Text tone="muted">No se pudo cambiar. Intenta de nuevo.</Text>}
      <Button
        size="sm"
        variant={following ? "ghost" : "secondary"}
        loading={toggle.isPending}
        onClick={() => {
          toggle.mutate(!following);
        }}
      >
        {following ? "Dejar de seguir" : label}
      </Button>
    </Stack>
  );
}
