"""HIF-254: one rule for a pending recurso, shared by the case service and the offline replay."""

import pytest

from platform_api.services.case_facts import recursos_pending
from platform_api.services.seia_fsm_gen import Event


@pytest.mark.parametrize(
    ("steps", "pending"),
    [
        ([], set()),
        ([Event.FILE_REPOSICION], {"reposicion_pending"}),
        ([Event.FILE_REPOSICION, Event.REJECT_REPOSICION], set()),
        ([Event.FILE_REPOSICION, Event.UPHOLD_REPOSICION], set()),
        ([Event.FILE_REPOSICION, Event.FILE_REPOSICION, Event.REJECT_REPOSICION], {"reposicion_pending"}),
        ([Event.REJECT_REPOSICION], set()),  # a decision with no filing: nothing pending (the Cerrillos record)
        ([Event.REQUEST_INVALIDACION], {"invalidacion_pending"}),
        ([Event.REQUEST_INVALIDACION, Event.OPEN_INVALIDACION], {"invalidacion_pending"}),  # opening does not decide
        ([Event.REQUEST_INVALIDACION, Event.OPEN_INVALIDACION, Event.REJECT_INVALIDACION], set()),
        ([Event.REQUEST_INVALIDACION, Event.FILE_REPOSICION], {"invalidacion_pending", "reposicion_pending"}),
        ([None, Event.FILE_REPOSICION], {"reposicion_pending"}),  # a history row with no event counts for nothing
    ],
)
def test_a_recurso_is_pending_while_more_were_brought_than_decided(
    steps: list[Event | None], pending: set[str]
) -> None:
    assert recursos_pending(steps) == pending


def test_the_history_rows_store_events_as_text_and_still_count() -> None:
    assert recursos_pending(["file_reposicion"]) == {"reposicion_pending"}
