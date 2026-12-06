"""The case inbox: which states wait on a role (HIF-174)."""

from platform_api.services import seia_fsm_gen as fsm


def waiting_states(actor: fsm.Actor) -> frozenset[fsm.State]:
    """The states in which the kernel gives ``actor`` a rule, leaving out the recursos of Ley 19.880 that
    keep the case where it is (HIF-174): one stays open to a party in almost every state, so a case
    where it is merely possible is not waiting on that party. The case's actions still offer them."""
    return frozenset(
        row.source
        for row in fsm.TABLE
        if row.actor is actor and not (row.event in fsm.RECURSO_EVENTS and row.source is row.target)
    )
