"""HIF-216, ADR-0037: a fact the law makes an actor's own statement is declared with that actor's step.

The titular files a DIA under oath, with the antecedents that justify that the project has no art. 11
effect (Ley 19.300 arts. 2 f, 12 bis b and 18): ``file_dia`` carries that declaration. Nothing else may
be declared, by anyone, with any other step; facts sent as before are still ignored (J-25).
"""

import itertools
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from hif_db.models import SeiaCase
from platform_api.services import case_facts
from platform_api.services import seia_fsm_gen as fsm

_KEYS = (f"declared-{n}" for n in itertools.count())


def _dia(client: TestClient) -> int:
    body = {"name": "Planta Sintética", "instrument": "DIA", "idempotency_key": next(_KEYS)}
    case_id: int = client.post("/api/projects", json=body).json()["case_id"]
    assert _step(client, case_id, "assess_listed", "titular").status_code == 200
    return case_id


def _step(client: TestClient, case_id: int, event: str, actor: str, **extra: object) -> Any:
    body = {"event": event, "actor": actor, "idempotency_key": next(_KEYS), **extra}
    return client.post(f"/api/cases/{case_id}/events", json=body)


def test_the_titular_files_a_dia_declaring_no_art_11_effect(client: TestClient) -> None:
    filed = _step(client, _dia(client), "file_dia", "titular", declarations=["no_art_11_effect"])

    assert filed.status_code == 200, filed.text
    body = filed.json()
    assert body["state"] == "filed"
    assert "is_dia" in body["facts"]
    # The declaration is on the record: the step was judged on it.
    assert "no_art_11_effect" in body["history"][-1]["guards"]


def test_a_dia_filed_without_the_declaration_is_rejected(client: TestClient) -> None:
    assert _step(client, _dia(client), "file_dia", "titular").status_code == 409


def test_the_declaration_is_not_a_stored_fact_of_the_case(client: TestClient, session: Session) -> None:
    """It belongs to the filing step, kept in its guards: the case's stored facts never gain it."""
    case_id = _dia(client)
    assert _step(client, case_id, "file_dia", "titular", declarations=["no_art_11_effect"]).status_code == 200
    case = session.get(SeiaCase, case_id)
    assert case is not None
    session.refresh(case)
    assert "no_art_11_effect" not in case.facts


def test_a_retried_filing_returns_the_first_outcome(client: TestClient) -> None:
    case_id = _dia(client)
    body = {"event": "file_dia", "actor": "titular", "idempotency_key": "una-vez", "declarations": ["no_art_11_effect"]}
    first = client.post(f"/api/cases/{case_id}/events", json=body)
    again = client.post(f"/api/cases/{case_id}/events", json=body)
    assert (first.status_code, again.status_code) == (200, 200)
    assert len(again.json()["history"]) == len(first.json()["history"])


def test_only_the_titular_filing_a_dia_may_declare_it(client: TestClient) -> None:
    case_id = _dia(client)
    assert _step(client, case_id, "file_eia", "titular", declarations=["no_art_11_effect"]).status_code == 422
    assert _step(client, case_id, "file_dia", "sea", declarations=["no_art_11_effect"]).status_code == 422


def test_a_fact_no_step_declares_is_refused(client: TestClient) -> None:
    case_id = _dia(client)
    refused = _step(client, case_id, "file_dia", "titular", declarations=["no_art_11_effect", "pac_due"])
    assert refused.status_code == 422
    assert "pac_due" in refused.text


def test_facts_sent_the_old_way_are_still_ignored(client: TestClient) -> None:
    """J-25: only ``declarations`` is read, and only what the table allows."""
    assert _step(client, _dia(client), "file_dia", "titular", facts=["no_art_11_effect"]).status_code == 409


def test_every_declarable_fact_is_a_kernel_guard_of_its_step_with_a_source() -> None:
    for (event, actor), declarable in case_facts.DECLARATIONS.items():
        guards = {g for t in fsm.TABLE if (t.event, t.actor) == (event, actor) for g in t.guards}
        assert declarable.facts <= guards, (event, actor)
        assert declarable.legal_source
