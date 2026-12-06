"""HIF-115: the loop and concurrent workers. Two workers on committed rows send each delivery once."""

import asyncio
import threading
from collections.abc import Iterator

import pytest
from sqlalchemy import delete, select
from sqlalchemy.engine import Engine
from sqlmodel import col

from hif_db.models import AppUser, Expediente, Notification, NotificationDelivery, Project, SeiaCase
from hif_db.service import DatabaseService
from platform_api.services.notifications.delivery import Outcome, deliver_due
from platform_api.services.notifications.mailer import EmailMessage
from platform_api.services.notifications.worker import run_worker
from tests.platform.notifications.fakes import NOW, make_case, make_user, queue_notice

BASE = "https://territoria.example"


@pytest.fixture
def committed(engine: Engine) -> Iterator[tuple[DatabaseService, list[int]]]:
    """Two deliveries committed for real, so two sessions can contend for them; removed afterwards."""
    db = DatabaseService(engine=engine)
    with db.transaction() as s:
        case = make_case(s, 501)
        ids = [queue_notice(s, make_user(s, f"w{i}"), case, key=f"w{i}").id for i in range(2)]
        case_id = case.id
        expediente = s.get_one(Expediente, case.expediente_id)
        expediente_id, project_id = expediente.id, expediente.project_id
    yield db, ids
    with db.transaction() as s:
        notices = list(
            s.scalars(select(col(NotificationDelivery.notification_id)).where(col(NotificationDelivery.id).in_(ids)))
        )
        users = list(s.scalars(select(col(Notification.user_id)).where(col(Notification.id).in_(notices))))
        s.execute(delete(NotificationDelivery).where(col(NotificationDelivery.id).in_(ids)))
        s.execute(delete(Notification).where(col(Notification.id).in_(notices)))
        s.execute(delete(AppUser).where(col(AppUser.id).in_(users)))
        s.execute(delete(SeiaCase).where(col(SeiaCase.id) == case_id))
        s.execute(delete(Expediente).where(col(Expediente.id) == expediente_id))
        s.execute(delete(Project).where(col(Project.id) == project_id))


class BlockingMailer:
    """Holds its first send until released, so a second worker runs while the first holds a row."""

    def __init__(self) -> None:
        self.entered = threading.Event()
        self.release = threading.Event()
        self.keys: list[str] = []
        self._lock = threading.Lock()

    def send(self, _message: EmailMessage, *, idempotency_key: str) -> str:
        with self._lock:
            first = not self.keys
            self.keys.append(idempotency_key)
        if first:
            self.entered.set()
            assert self.release.wait(10)
        return idempotency_key


def test_two_workers_send_each_delivery_once(committed: tuple[DatabaseService, list[int]]) -> None:
    db, ids = committed
    mailer = BlockingMailer()
    results: dict[str, list[Outcome]] = {}

    def worker(name: str) -> None:
        results[name] = deliver_due(db, mailer, now=lambda: NOW, base_url=BASE, limit=10)

    first = threading.Thread(target=worker, args=("first",))
    first.start()
    assert mailer.entered.wait(10)
    worker("second")  # runs while the first holds its row: it must skip that row
    mailer.release.set()
    first.join(10)
    assert sorted(mailer.keys) == sorted(f"notification-delivery/{i}" for i in ids)
    assert len(results["first"]) + len(results["second"]) == 2
    with db.read() as s:
        statuses = [s.get_one(NotificationDelivery, i).status for i in ids]
    assert statuses == ["sent", "sent"]


def test_a_failing_pass_is_logged_and_the_loop_goes_on(caplog: pytest.LogCaptureFixture) -> None:
    calls: list[int] = []
    third = asyncio.Event()

    def flaky_pass() -> None:
        calls.append(1)
        if len(calls) == 3:
            loop.call_soon_threadsafe(third.set)
        if len(calls) == 1:
            raise RuntimeError("database went away")

    async def scenario() -> None:
        stop = asyncio.Event()
        task = asyncio.create_task(run_worker(flaky_pass, interval=0.01, stop=stop))
        await asyncio.wait_for(third.wait(), 2)
        stop.set()
        await asyncio.wait_for(task, 2)

    loop = asyncio.new_event_loop()
    try:
        loop.run_until_complete(scenario())
    finally:
        loop.close()
    assert len(calls) >= 3
    assert "database went away" in caplog.text


def test_the_loop_stops_promptly_on_shutdown() -> None:
    async def scenario() -> None:
        stop = asyncio.Event()
        task = asyncio.create_task(run_worker(lambda: None, interval=3600, stop=stop))
        await asyncio.sleep(0.05)
        stop.set()
        await asyncio.wait_for(task, 1)  # does not wait out the hour

    asyncio.run(scenario())


def test_the_app_does_not_start_the_worker_in_tests(monkeypatch: pytest.MonkeyPatch) -> None:
    from fastapi.testclient import TestClient

    from platform_api import main

    def must_not_run(*_: object, **__: object) -> None:
        raise AssertionError("the delivery worker started")

    monkeypatch.setattr(main, "delivery_pass", must_not_run)
    with TestClient(main.create_app(worker=False)) as client:
        assert client.get("/api/health").status_code == 200


def test_a_pass_stops_between_deliveries_when_asked(committed: tuple[DatabaseService, list[int]]) -> None:
    db, _ = committed
    sent: list[str] = []

    class CountingMailer:
        def send(self, _message: EmailMessage, *, idempotency_key: str) -> str:
            sent.append(idempotency_key)
            return idempotency_key

    outcomes = deliver_due(
        db, CountingMailer(), now=lambda: NOW, base_url=BASE, limit=10, should_stop=lambda: len(sent) >= 1
    )
    assert len(outcomes) == 1  # the second delivery waits for the next process
