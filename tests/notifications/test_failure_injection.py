"""Failure-injection tests for notification delivery (M3: concurrency and robustness).

Two failures are injected on a real file database, with real worker threads:

1. The notification store is unavailable while a booking is made through the real API and the real
   app wiring (lifespan, publisher, subscriber). The booking must still succeed and stay CONFIRMED
   (M1 promise: a notification failure never rolls back a booking), the failure must be logged at
   ERROR, and the same running app must notify again once the store is back.
2. Another writer holds SQLite's write lock for longer than the lock wait while a notification is
   delivered. The delivery must fail cleanly (rolled back, logged, nothing raised on the worker),
   and the next event must be delivered by the same executor.
"""

import logging
from collections.abc import Callable, Iterator
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import UTC, datetime, time, timedelta
from time import monotonic, sleep
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, event, select
from sqlalchemy.orm import Session, sessionmaker

import app.bookings.router as bookings_router
import app.main as main_module
from app.bookings.models import Booking
from app.bookings.publisher import BookingEventPublisher
from app.core.db import Base, get_session
from app.core.deps import CurrentUser, get_current_user
from app.core.enums import BookingStatus, Role
from app.core.events import BookingConfirmed
from app.facilities.models import Facility, FacilityOperatingHours
from app.main import app
from app.notifications.factory import NotificationFactory
from app.notifications.models import Notification
from app.notifications.subscriber import NotificationSubscriber
from app.users.models import User

STUDENT_ID = 1
SUBSCRIBER_LOGGER = "app.notifications.subscriber"
SHORT_BUSY_TIMEOUT_MS = 200


def _add_user(factory: Callable[[], Session], user_id: int) -> None:
    with factory() as session:
        session.add(
            User(
                id=user_id,
                name=f"User {user_id}",
                email=f"user{user_id}@example.com",
                role=Role.STUDENT,
                password_hash="not-used",
            )
        )
        session.commit()


def _notifications(factory: Callable[[], Session], user_id: int) -> list[Notification]:
    with factory() as session:
        query = select(Notification).where(Notification.user_id == user_id)
        return list(session.scalars(query))


def _delivery_errors(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [
        r for r in caplog.records if r.name == SUBSCRIBER_LOGGER and r.levelno == logging.ERROR
    ]


def _wait_until(condition: Callable[[], bool], timeout: float = 10.0) -> bool:
    """Poll until the condition holds; delivery runs on a worker thread the test cannot join."""
    deadline = monotonic() + timeout
    while monotonic() < deadline:
        if condition():
            return True
        sleep(0.02)
    return False


def _slot(start: datetime) -> dict[str, Any]:
    return {
        "facility_id": 1,
        "start_at": start.isoformat(),
        "end_at": (start + timedelta(hours=1)).isoformat(),
    }


# --- Scenario 1: notification store unavailable during a real booking ---------------------------


@pytest.fixture
def wired_app(
    monkeypatch: pytest.MonkeyPatch, session_factory_file: sessionmaker[Session]
) -> Iterator[datetime]:
    """Run the real app wiring on the file database with a fresh publisher.

    Returns a bookable start time (10:00 two days from now, inside the facility's hours).
    """
    start = datetime.now(UTC).replace(tzinfo=None, hour=10, minute=0, second=0, microsecond=0)
    start += timedelta(days=2)
    _add_user(session_factory_file, STUDENT_ID)
    with session_factory_file() as session:
        session.add(Facility(id=1, name="Lab", capacity=30, requires_approval=False, active=True))
        session.flush()
        session.add(
            FacilityOperatingHours(
                facility_id=1, weekday=start.weekday(), opens_at=time(8, 0), closes_at=time(20, 0)
            )
        )
        session.commit()

    publisher = BookingEventPublisher()
    monkeypatch.setattr(main_module, "engine", session_factory_file.kw["bind"])
    monkeypatch.setattr(main_module, "session_factory", session_factory_file)
    monkeypatch.setattr(main_module, "booking_events", publisher)
    monkeypatch.setattr(bookings_router, "booking_events", publisher)

    def _session() -> Iterator[Session]:
        with session_factory_file() as session:
            yield session

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_current_user] = lambda: CurrentUser(STUDENT_ID, Role.STUDENT)
    yield start
    app.dependency_overrides.clear()


def test_booking_is_kept_when_the_notification_store_fails_and_notifying_recovers(
    wired_app: datetime,
    session_factory_file: sessionmaker[Session],
    caplog: pytest.LogCaptureFixture,
) -> None:
    start = wired_app
    file_engine: Engine = session_factory_file.kw["bind"]

    with caplog.at_level(logging.ERROR, logger=SUBSCRIBER_LOGGER), TestClient(app) as client:
        # Inject the failure after start-up: the notification table disappears.
        with file_engine.begin() as connection:
            connection.exec_driver_sql("DROP TABLE notifications")

        first = client.post("/bookings", json=_slot(start))
        assert first.status_code == 201
        assert first.json()["status"] == "CONFIRMED"
        first_id = first.json()["id"]
        assert _wait_until(lambda: len(_delivery_errors(caplog)) == 1)

        # The store comes back; the same running app (same worker pool) must notify again.
        Base.metadata.create_all(file_engine)
        second = client.post("/bookings", json=_slot(start + timedelta(hours=2)))
        assert second.status_code == 201
        second_id = second.json()["id"]
    # Leaving the block ran the lifespan shutdown, which waits for queued notifications.

    with session_factory_file() as session:
        stored = session.get(Booking, first_id)
        assert stored is not None
        assert stored.status == BookingStatus.CONFIRMED

    errors = _delivery_errors(caplog)
    assert len(errors) == 1
    assert errors[0].exc_info is not None
    assert f"(booking {first_id})" in errors[0].getMessage()

    notes = _notifications(session_factory_file, STUDENT_ID)
    assert len(notes) == 1
    assert notes[0].event_type == "BOOKING_CONFIRMED"
    assert f"#{second_id} " in notes[0].message


# --- Scenario 2: database locked by another writer during delivery ------------------------------


class RecordingExecutor(ThreadPoolExecutor):
    """A one-worker ThreadPoolExecutor that keeps every Future, so the test can wait for one."""

    def __init__(self) -> None:
        super().__init__(max_workers=1, thread_name_prefix="notify-test")
        self.futures: list[Future[Any]] = []

    def submit(self, fn: Callable[..., Any], /, *args: Any, **kwargs: Any) -> Future[Any]:
        """Schedule fn like ThreadPoolExecutor and remember its Future."""
        future = super().submit(fn, *args, **kwargs)
        self.futures.append(future)
        return future


@pytest.fixture
def short_wait_factory(file_engine: Engine) -> sessionmaker[Session]:
    """Sessions on the file database that wait 200 ms for the write lock instead of 5 s.

    The extra connect listener runs after make_engine's own, so it overrides the 5 s wait;
    dispose() drops pooled connections that were opened before it was added.
    """

    def _short_busy_timeout(dbapi_connection: Any, _connection_record: Any) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute(f"PRAGMA busy_timeout={SHORT_BUSY_TIMEOUT_MS}")
        cursor.close()

    event.listen(file_engine, "connect", _short_busy_timeout)
    file_engine.dispose()
    return sessionmaker(bind=file_engine)


def _confirmed(booking_id: int, user_id: int) -> BookingConfirmed:
    return BookingConfirmed(
        booking_id=booking_id,
        user_id=user_id,
        facility_id=3,
        occurred_at=datetime(2026, 12, 5, tzinfo=UTC),
    )


def test_delivery_during_a_database_lock_fails_cleanly_and_the_worker_recovers(
    short_wait_factory: sessionmaker[Session],
    file_engine: Engine,
    caplog: pytest.LogCaptureFixture,
) -> None:
    _add_user(short_wait_factory, user_id=7)
    executor = RecordingExecutor()
    subscriber = NotificationSubscriber(NotificationFactory(), short_wait_factory, executor)

    # Another writer takes SQLite's write lock (BEGIN IMMEDIATE) and keeps it.
    holder = file_engine.connect()
    holder.begin()
    try:
        with caplog.at_level(logging.ERROR, logger=SUBSCRIBER_LOGGER):
            subscriber.handle(_confirmed(booking_id=1, user_id=7))
            # result() re-raises anything _deliver raised; it must finish without raising.
            assert executor.futures[0].result(timeout=10) is None
    finally:
        holder.rollback()
        holder.close()

    # Lock released: the same executor delivers the next event.
    subscriber.handle(_confirmed(booking_id=2, user_id=7))
    executor.shutdown(wait=True)
    assert executor.futures[1].exception() is None

    errors = _delivery_errors(caplog)
    assert len(errors) == 1
    assert "(booking 1)" in errors[0].getMessage()
    assert errors[0].exc_info is not None
    assert "database is locked" in str(errors[0].exc_info[1])

    notes = _notifications(short_wait_factory, user_id=7)
    assert len(notes) == 1
    assert "#2 " in notes[0].message
