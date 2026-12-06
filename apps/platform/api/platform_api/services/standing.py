"""Standing read from the caller's own record (HIF-214, ADR-0037), never from the client (J-25).

- Each step records who took it (``case_event.taken_by``) and each observation who filed it
  (``citizen_observation.filer_key``), both as the same keyed hash of the Cognito subject, never the subject:
  the database alone shows only opaque hashes; matching them to people takes the user pool's list too.
- A citizen who filed an observation in the case's PAC may bring the reclamación for observations not
  considered (Ley 19.300 arts. 20, 29 inc. 4, 30 bis inc. 5; corpus ``seia/appeals-and-rca.md``). Whether
  they were considered is for the deciding body.
- Whoever brought the reclamación or asked for the invalidación is the one who may sue on it (Ley 20.600
  arts. 17, 18; the record says who).

Standing for reposición and invalidación (an *interesado*, Ley 19.880 art. 21) is not decided (ADR-0037).
"""

import hashlib
import hmac
from collections.abc import Mapping, Sequence

from sqlalchemy.orm import Session

from hif_db.models import CaseEvent, SeiaCase
from hif_db.repositories.participation import ParticipationRepository
from platform_api.services import seia_fsm_gen as fsm

FILER_SALT = b"hif-territoria/citizen-observation-filer/v1"
"""The fixed HMAC key of the actor hash (HIF-214). Public, like this repository, by the owner's choice: it
keeps Cognito subjects out of the tables, so matching a hash to a person takes the user pool's list. Changing
it orphans every stored hash."""

STANDING = "actor_has_standing"

OWN_STEPS: Mapping[fsm.Event, str] = {
    fsm.Event.FILE_RECLAMACION: "actor_filed_reclamacion",
    fsm.Event.REQUEST_INVALIDACION: "actor_requested_invalidacion",
}
"""A recurso the caller brought, and the fact it gives them."""

FROM_OBSERVATION = frozenset({fsm.Event.FILE_RECLAMACION})
"""The steps whose standing an observation in the case's PAC gives (arts. 20, 29, 30 bis)."""

PAC_KINDS = frozenset({"pac", "pac_new_round"})
"""The PAC and its new round after a substantive Adenda (Ley 19.300 arts. 29, 30 bis): both are its observations."""


def filer_key(sub: str) -> str:
    """The keyed hash stored for ``sub``: who took a step, who filed an observation. Never the subject."""
    return hmac.new(FILER_SALT, sub.encode(), hashlib.sha256).hexdigest()


def own_steps(history: Sequence[CaseEvent], sub: str) -> frozenset[str]:
    """The recurso facts ``sub``'s own steps give."""
    return frozenset(
        OWN_STEPS[fsm.Event(e.event)]
        for e in history
        if e.kind == "step" and e.taken_by == filer_key(sub) and e.event is not None and e.event in OWN_STEPS
    )


def caller_facts(
    session: Session, case: SeiaCase, history: Sequence[CaseEvent], event: fsm.Event, *, actor: fsm.Actor, sub: str
) -> frozenset[str]:
    """The facts the caller's own record gives for taking ``event`` as ``actor`` now."""
    facts = set(own_steps(history, sub))
    if (
        actor is fsm.Actor.CITIZEN
        and event in FROM_OBSERVATION
        and case.expediente_id is not None
        and _filed_in_pac(session, case.expediente_id, sub)
    ):
        facts.add(STANDING)
    return frozenset(facts)


def attainable_for(event: fsm.Event) -> frozenset[str]:
    """The facts a caller's own record can give for ``event``: a move missing only these may succeed."""
    return frozenset(OWN_STEPS.values()) | ({STANDING} if event in FROM_OBSERVATION else frozenset())


def _filed_in_pac(session: Session, expediente_id: int, sub: str) -> bool:
    return ParticipationRepository(session).filed_by(expediente_id, filer_key(sub), PAC_KINDS)
