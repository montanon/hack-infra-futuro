"""The shared similares adapter (HIF-263): cutoff, denylist, evaluator tool and API wiring."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from hif_db import service as db_service
from hif_db.models import Expediente as SeiaProject
from platform_api.services.seia_evaluator.evaluation_contracts import ComplementaryIcsaraProposal
from platform_api.services.seia_evaluator.seia_evaluator_agent import (
    COMPLEMENTARY_ICSARA_OUTPUT_TOOL,
    evaluate_round_two,
    round_two_agent,
)
from platform_api.services.seia_evaluator.seia_evaluator_tools import SimilarProjectsAnswer
from platform_api.services.seia_evaluator.similar_projects import SimilarProjectsQuery
from tests.platform.seia_evaluator_support import (
    SYNTHETIC_EXPEDIENTE_ID,
    SYNTHETIC_FILED_ON,
    Script,
    Step,
    call,
    complementary_args,
    evaluator_limits,
    follow_up_args,
    round_two_request,
    unreachable_client,
    velum_settings,
)

Factory = Callable[..., SeiaProject]
TOOL = "find_similar_projects"


class _ReadSessionService:
    """Minimal DatabaseService stand-in whose ``read()`` yields the per-test rolled-back session."""

    def __init__(self, session: Session) -> None:
        self._session = session

    @contextmanager
    def read(self) -> Iterator[Session]:
        yield self._session


def _round_two_output() -> Step:
    return call(COMPLEMENTARY_ICSARA_OUTPUT_TOOL, complementary_args(follow_up_args("1.1", "reitera", 2)))


def _tool_answer(script: Script, turn: int) -> SimilarProjectsAnswer:
    returns = script.tool_returns(turn, TOOL)
    assert len(returns) == 1
    answer = returns[0]
    assert isinstance(answer, SimilarProjectsAnswer)
    return answer


@pytest.mark.anyio
async def test_round_two_evaluator_tool_returns_real_similares_and_applies_cutoff(
    session: Session,
    make_project: Factory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    make_project(
        id_expediente="9500000001",
        letra_tipologia="b.1",
        comunas="Cerrillos",
        region="RM",
        name="Centro Datos Anterior Sintético",
        estado="Aprobado",
        filed_on=date(2018, 6, 1),
    )
    make_project(
        id_expediente="9500000002",
        letra_tipologia="b.1",
        comunas="Cerrillos",
        region="RM",
        name="Proyecto Sin Fecha Sintético",
        filed_on=None,
    )
    make_project(
        id_expediente="9500000003",
        letra_tipologia="b.1",
        comunas="Cerrillos",
        region="RM",
        filed_on=SYNTHETIC_FILED_ON,
    )
    make_project(
        id_expediente="9500000004",
        letra_tipologia="b.1",
        comunas="Cerrillos",
        region="RM",
        filed_on=date(2021, 3, 15),
    )
    make_project(
        id_expediente=SYNTHETIC_EXPEDIENTE_ID,
        letra_tipologia="b.1",
        comunas="Cerrillos",
        region="RM",
        filed_on=date(2017, 1, 1),
    )
    make_project(
        id_expediente="9500000005",
        letra_tipologia="b.1",
        comunas="Cerrillos",
        region="RM",
        filed_on=date(2018, 2, 1),
    )
    monkeypatch.setattr(db_service, "get_database_service", lambda: _ReadSessionService(session))

    script = Script(call(TOOL, {"typology": "b.1", "comuna": "Cerrillos", "limit": 5}), _round_two_output())
    with round_two_agent.override(model=script.model):
        evaluation = await evaluate_round_two(
            round_two_request(),
            velum_settings(),
            unreachable_client(),
            limits=evaluator_limits(),
            excluded_expedientes=frozenset({"9500000005"}),
        )

    assert isinstance(evaluation, ComplementaryIcsaraProposal)
    answer = _tool_answer(script, 1)
    assert answer.available is True
    by_id = {p.expediente_id: p for p in answer.projects}
    assert set(by_id) == {"9500000001", "9500000002"}
    earlier = by_id["9500000001"]
    assert earlier.name == "Centro Datos Anterior Sintético"
    assert earlier.typology == "b.1"
    assert earlier.region == "RM"
    assert earlier.filed_on == date(2018, 6, 1)
    assert earlier.outcome == "Aprobado"


@pytest.mark.anyio
async def test_similar_projects_finder_populates_mined_observation_summaries(
    session: Session,
    make_project: Factory,
) -> None:
    from platform_api.services.seia_evaluator.similar_projects import similar_projects_finder

    make_project(
        id_expediente="2161802015",
        letra_tipologia="b.1",
        comunas="Cerrillos",
        region="RM",
        name="Proyecto Con Problemas Sintético",
        filed_on=date(2018, 5, 1),
    )
    make_project(
        id_expediente="9500000011",
        letra_tipologia="b.1",
        comunas="Cerrillos",
        region="RM",
        filed_on=date(2020, 1, 1),
    )

    finder = similar_projects_finder(session)
    found = await finder(
        SimilarProjectsQuery(typology="b.1", comuna="Cerrillos"),
        excluded_expedientes=frozenset(),
        filed_before=SYNTHETIC_FILED_ON,
        limit=5,
    )

    assert [p.expediente_id for p in found] == ["2161802015"]
    assert found[0].name == "Proyecto Con Problemas Sintético"
    assert 1 <= len(found[0].observation_summaries) <= 20


def test_adapter_cutoff_excludes_same_day_and_later_and_overfetches_past_late_matches(
    session: Session,
    make_project: Factory,
) -> None:
    from platform_api.services.similares_adapter import find_similares

    for seia_id in range(9500000101, 9500000107):
        make_project(id_expediente=seia_id, letra_tipologia="x.1", comunas="Pudahuel", filed_on=date(2023, 1, 1))
    make_project(id_expediente=9500000199, letra_tipologia="x.1", comunas="Pudahuel", filed_on=date(2020, 1, 1))
    make_project(id_expediente=9500000201, letra_tipologia="x.1", comunas="Pudahuel", filed_on=date(2018, 1, 1))
    make_project(id_expediente=9500000202, letra_tipologia="x.1", comunas="Pudahuel", filed_on=date(2019, 1, 1))

    result = find_similares(
        session,
        letra_tipologia="x.1",
        comuna="Pudahuel",
        filed_before=date(2020, 1, 1),
        limit=2,
    )

    assert [s.scored.id_expediente for s in result.similars] == ["9500000201", "9500000202"]


def test_adapter_excluded_and_late_expedientes_do_not_leak_into_aggregates(
    session: Session,
    make_project: Factory,
) -> None:
    from platform_api.services.similares_adapter import find_similares

    make_project(id_expediente="2161802015", letra_tipologia="x.1", comunas="Pudahuel", filed_on=date(2022, 1, 1))
    make_project(id_expediente="2143763121", letra_tipologia="x.1", comunas="Pudahuel", filed_on=date(2018, 1, 1))
    make_project(id_expediente="9500000301", letra_tipologia="x.1", comunas="Pudahuel", filed_on=date(2018, 6, 1))

    result = find_similares(
        session,
        letra_tipologia="x.1",
        comuna="Pudahuel",
        excluded_expedientes=frozenset({"2143763121"}),
        filed_before=date(2020, 1, 1),
        limit=5,
    )

    assert [s.scored.id_expediente for s in result.similars] == ["9500000301"]
    assert result.timeline == ()
    assert result.catalog == ()
    assert result.prediction.problemas_esperados == ()
    assert result.coverage.sin_expediente == ("9500000301",)
    assert result.coverage.sin_problemas == ()


def test_adapter_returns_empty_result_when_cutoff_excludes_all_matches(
    session: Session,
    make_project: Factory,
) -> None:
    from platform_api.services.similares_adapter import find_similares

    make_project(id_expediente="9500000401", letra_tipologia="x.1", comunas="Pudahuel", filed_on=date(2024, 1, 1))

    result = find_similares(
        session,
        letra_tipologia="x.1",
        comuna="Pudahuel",
        filed_before=date(2020, 1, 1),
    )

    assert result.similars == ()
    assert result.timeline == ()
    assert result.catalog == ()
    assert result.prediction.dias_hasta_rca is None


@pytest.mark.anyio
async def test_similar_projects_finder_reports_unavailable_when_database_is_unreachable(
    unreachable_session: Session,
) -> None:
    from platform_api.services.seia_evaluator.similar_projects import similar_projects_finder

    script = Script(call(TOOL, {"typology": "b.1"}), _round_two_output())
    with round_two_agent.override(model=script.model):
        evaluation = await evaluate_round_two(
            round_two_request(),
            velum_settings(),
            unreachable_client(),
            limits=evaluator_limits(),
            similar_projects=similar_projects_finder(unreachable_session),
        )

    assert isinstance(evaluation, ComplementaryIcsaraProposal)
    answer = _tool_answer(script, 1)
    assert answer.available is False
    assert answer.projects == []
    assert "no los inventes" in answer.note


def test_api_similares_keeps_its_response_shape_through_the_shared_adapter(
    client: TestClient,
    make_project: Factory,
) -> None:
    make_project(
        id_expediente="9500000501",
        letra_tipologia="x.1",
        comunas="Pudahuel",
        name="Proyecto API Sintético",
        filed_on=date(2022, 4, 10),
    )
    response = client.get(
        "/api/similares",
        params={"lon": "-70.66", "lat": "-33.44", "letra_tipologia": "x.1", "comuna": "Pudahuel"},
    )
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"similars", "timeline", "catalog", "prediction", "coverage"}
    assert [s["id_expediente"] for s in body["similars"]] == ["9500000501"]
    assert body["similars"][0]["name"] == "Proyecto API Sintético"
