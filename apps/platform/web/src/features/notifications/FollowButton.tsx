import { Button } from "@hif/web/ui";

import { useFollow } from "./data";

/** "Seguir caso" / "Dejar de seguir": a follower hears about every step of the case. */
export function FollowButton({ caseId }: { caseId: number }) {
  const { state, toggle } = useFollow(caseId);
  if (state.data === undefined) return null; // signed out (401) or still loading: no button
  const following = state.data;
  return (
    <Button
      size="sm"
      variant={following ? "ghost" : "secondary"}
      loading={toggle.isPending}
      onClick={() => {
        toggle.mutate(!following);
      }}
    >
      {following ? "Dejar de seguir" : "Seguir caso"}
    </Button>
  );
}
