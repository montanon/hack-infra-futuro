"""HIF-216, ADR-0037: what the law leaves to the SEA's judgement, the SEA finds with the step that rests on it.

- A DIA's PAC is due only once the SEA orders it, after a request (Ley 19.300 art. 30 bis; RSEIA art. 94).
- A new round opens when the SEA finds the Adenda substantive (Ley 19.300 arts. 29 and 30 bis; RSEIA arts. 92
  and 96); that one is due (an EIA, or a DIA that had its PAC) follows from the record.
- The PCPI opens when the SEA finds indigenous groups directly affected (RSEIA art. 85), and its meetings are
  held when the project is in or near indigenous land (RSEIA art. 86).

No one else may state these, nor may the SEA state them with any other step (corpus `seia/participation.md`).
"""

import itertools
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from hif_db.models import CaseEvent, SeiaCase
from platform_api.services import case_facts

_KEYS = (f"found-{n}" for n in itertools.count())


def _case(client: TestClient, instrument: str) -> int:
    body = {"name": "Planta Sintética", "instrument": instrument, "idempotency_key": next(_KEYS)}
    case_id: int = client.post("/api/projects", json=body).json()["case_id"]
    assert _step(client, case_id, "assess_listed", "titular").status_code == 200
    filing = {"declarations": ["no_art_11_effect"]} if instrument == "DIA" else {}
    filed = _step(client, case_id, f"file_{instrument.lower()}", "titular", **filing)
    assert filed.status_code == 200, filed.text
    assert _step(client, case_id, "admit", "sea").status_code == 200
    return case_id


def _step(client: TestClient, case_id: int, event: str, actor: str, **extra: object) -> Any:
    body = {"event": event, "actor": actor, "idempotency_key": next(_KEYS), **extra}
    return client.post(f"/api/cases/{case_id}/events", json=body)


def _to_adenda_review(client: TestClient, case_id: int) -> None:
    assert _step(client, case_id, "issue_icsara", "sea").status_code == 200
    assert _step(client, case_id, "file_adenda", "titular").status_code == 200


def _enabled(client: TestClient, case_id: int, actor: str) -> list[dict[str, Any]]:
    enabled: list[dict[str, Any]] = client.get(f"/api/cases/{case_id}", params={"actor": actor}).json()["enabled"]
    return enabled


def _offered(client: TestClient, case_id: int, actor: str, event: str) -> dict[str, Any]:
    return next(e for e in _enabled(client, case_id, actor) if e["event"] == event)


def test_the_sea_orders_a_requested_dia_pac_by_finding_it_due(client: TestClient) -> None:
    case_id = _case(client, "DIA")
    assert _step(client, case_id, "request_pac", "citizen").status_code == 200

    opened = _step(client, case_id, "open_pac", "sea", declarations=["pac_due"])

    assert opened.status_code == 200, opened.text
    assert "pac_due" in opened.json()["history"][-1]["guards"]


def test_no_pac_is_ordered_without_a_request(client: TestClient) -> None:
    refused = _step(client, _case(client, "DIA"), "open_pac", "sea", declarations=["pac_due"])
    assert refused.status_code == 422
    assert "request_pac" in refused.text


def test_without_the_finding_the_pac_is_not_opened(client: TestClient) -> None:
    case_id = _case(client, "DIA")
    assert _step(client, case_id, "request_pac", "citizen").status_code == 200
    assert _step(client, case_id, "open_pac", "sea").status_code == 409


def test_only_the_sea_finds_the_pac_due(client: TestClient) -> None:
    case_id = _case(client, "DIA")
    assert _step(client, case_id, "request_pac", "citizen", declarations=["pac_due"]).status_code == 422


def test_the_sea_opens_the_pcpi_finding_indigenous_groups_directly_affected(client: TestClient) -> None:
    case_id = _case(client, "EIA")
    assert _step(client, case_id, "open_pcpi", "sea").status_code == 409
    opened = _step(client, case_id, "open_pcpi", "sea", declarations=["indigenous_directly_affected"])
    assert opened.status_code == 200, opened.text


def test_the_sea_holds_the_meetings_finding_indigenous_land_nearby(client: TestClient) -> None:
    case_id = _case(client, "EIA")
    held = _step(client, case_id, "hold_indigenous_meetings", "sea", declarations=["indigenous_land_nearby"])
    assert held.status_code == 200, held.text


def test_a_substantive_adenda_opens_an_eias_new_round(client: TestClient) -> None:
    case_id = _case(client, "EIA")
    _to_adenda_review(client, case_id)
    assert _step(client, case_id, "open_new_participation_round", "sea").status_code == 409

    opened = _step(client, case_id, "open_new_participation_round", "sea", declarations=["adenda_substantive"])

    assert opened.status_code == 200, opened.text
    assert opened.json()["state"] == "new_participation_round"


def test_a_dia_that_had_no_pac_gets_no_new_round(client: TestClient) -> None:
    case_id = _case(client, "DIA")
    _to_adenda_review(client, case_id)
    refused = _step(client, case_id, "open_new_participation_round", "sea", declarations=["adenda_substantive"])
    assert refused.status_code == 409
    assert "new_round_due" in refused.text


def test_a_dia_that_had_its_pac_gets_a_new_round() -> None:
    def log(*events: str) -> list[CaseEvent]:
        return [
            CaseEvent(seq=n, kind="step", event=e, from_state="admitted", kernel_sha256="k", idempotency_key=f"k{n}")
            for n, e in enumerate(events, start=1)
        ]

    on = case_facts.legal_day(None)
    dia = frozenset({"is_dia"})
    assert "new_round_due" in case_facts.guard_facts(log("request_pac", "open_pac", "close_pac"), dia, on=on)
    assert "new_round_due" not in case_facts.guard_facts(log("issue_icsara", "file_adenda"), dia, on=on)
    assert "new_round_due" in case_facts.guard_facts(log("issue_icsara"), frozenset({"is_eia"}), on=on)
    # A DIA imported with its PAC already ordered (its order predates the history).
    assert "new_round_due" in case_facts.guard_facts(log("issue_icsara"), dia | {"pac_due"}, on=on)


def test_a_dia_through_its_pac_to_a_new_round(client: TestClient) -> None:
    case_id = _case(client, "DIA")
    assert _step(client, case_id, "request_pac", "citizen").status_code == 200
    assert _step(client, case_id, "open_pac", "sea", declarations=["pac_due"]).status_code == 200
    assert _step(client, case_id, "close_pac", "sea").status_code == 200
    _to_adenda_review(client, case_id)

    opened = _step(client, case_id, "open_new_participation_round", "sea", declarations=["adenda_substantive"])

    assert opened.status_code == 200, opened.text
    assert opened.json()["state"] == "new_participation_round"


def test_a_retried_order_returns_the_first_outcome_and_stores_no_fact(client: TestClient, session: Session) -> None:
    case_id = _case(client, "DIA")
    assert _step(client, case_id, "request_pac", "citizen").status_code == 200
    body = {"event": "open_pac", "actor": "sea", "idempotency_key": "orden-pac", "declarations": ["pac_due"]}
    first = client.post(f"/api/cases/{case_id}/events", json=body)
    again = client.post(f"/api/cases/{case_id}/events", json=body)

    assert (first.status_code, again.status_code) == (200, 200)
    assert len(again.json()["history"]) == len(first.json()["history"])
    case = session.get(SeiaCase, case_id)
    assert case is not None
    session.refresh(case)
    assert "pac_due" not in case.facts


def test_a_caller_cannot_assert_new_round_due(client: TestClient) -> None:
    case_id = _case(client, "DIA")
    _to_adenda_review(client, case_id)
    sent = _step(
        client, case_id, "open_new_participation_round", "sea", declarations=["adenda_substantive", "new_round_due"]
    )
    assert sent.status_code == 422


def test_the_titular_cannot_find_its_own_adenda_substantive(client: TestClient) -> None:
    case_id = _case(client, "EIA")
    _to_adenda_review(client, case_id)
    refused = _step(client, case_id, "open_new_participation_round", "titular", declarations=["adenda_substantive"])
    assert refused.status_code == 422


def test_the_case_view_says_what_the_actor_may_state_with_a_move(client: TestClient) -> None:
    case_id = _case(client, "DIA")
    assert _offered(client, case_id, "sea", "hold_indigenous_meetings")["declarable"] == ["indigenous_land_nearby"]
    # No order before a request: the SEA may not yet state the PAC due, so the move is not offered.
    assert not any(e["event"] == "open_pac" for e in _enabled(client, case_id, "sea"))

    assert _step(client, case_id, "request_pac", "citizen").status_code == 200

    assert _offered(client, case_id, "sea", "open_pac")["declarable"] == ["pac_due"]
