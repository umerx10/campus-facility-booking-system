"""Injected database failures for bookings (INS-06, risk R4): the store is locked by another user.

A second raw sqlite3 connection holds a lock on the file database while the code under test, on an
engine that waits only 100 ms for a lock, tries to write.

- A *writer* lock (`BEGIN IMMEDIATE`) blocks our own `BEGIN IMMEDIATE`, so the first flush fails.
- A *reader* lock (an open read transaction) lets our transaction start and flush, but blocks the
  COMMIT, which needs the database exclusively.

In both cases BookingRepository must roll back, log at ERROR and raise DataStoreUnavailable, which
the API returns as 503 instead of an unhandled 500.
"""

import logging
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, time

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, event, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.bookings.repository import BookingRepository
from app.bookings.router import get_booking_service
from app.bookings.service import BookingService
from app.core import exceptions as domain_errors
from app.core.db import make_engine
from app.core.deps import CurrentUser, get_current_user
from app.core.enums import BookingStatus, Role
from app.facilities.lookup import SqlFacilityLookup
from app.facilities.models import Facility, FacilityOperatingHours
from app.main import app
from app.users.models import User
from tests.bookings.fakes import FakePolicy, FakePublisher

NOW = datetime(2026, 11, 23, 8, 0)
START, END = datetime(2026, 11, 23, 10, 0), datetime(2026, 11, 23, 11, 0)
SHORT_BUSY_TIMEOUT_MS = 100
USER_ID, FACILITY_ID = 1, 1


@pytest.fixture
def impatient_engine(file_engine: Engine) -> Iterator[Engine]:
    """A seeded file database, reached through an engine that waits only 100 ms for a lock."""
    with Session(file_engine) as session:
        session.add(
            User(id=USER_ID, name="S", email="s@example.com", role=Role.STUDENT, password_hash="x")
        )
        session.add(
            Facility(
                id=FACILITY_ID, name="Lab", capacity=30, requires_approval=False, active=True
            )
        )
        session.flush()
        session.add(
            FacilityOperatingHours(
                facility_id=FACILITY_ID, weekday=0, opens_at=time(8, 0), closes_at=time(20, 0)
            )
        )
        session.commit()

    short_engine = make_engine(str(file_engine.url))

    def _short_wait(dbapi_connection, _record):  # type: ignore[no-untyped-def]
        dbapi_connection.execute(f"PRAGMA busy_timeout={SHORT_BUSY_TIMEOUT_MS}")

    event.listen(short_engine, "connect", _short_wait)
    yield short_engine
    short_engine.dispose()


@contextmanager
def writer_lock(engine: Engine) -> Iterator[None]:
    """Another connection holds SQLite's write lock."""
    other = sqlite3.connect(str(engine.url.database), isolation_level=None)
    other.execute("BEGIN IMMEDIATE")
    try:
        yield
    finally:
        other.execute("ROLLBACK")
        other.close()


@contextmanager
def reader_lock(engine: Engine) -> Iterator[None]:
    """Another connection is inside a read transaction, which blocks any COMMIT."""
    other = sqlite3.connect(str(engine.url.database), isolation_level=None)
    other.execute("BEGIN")
    other.execute("SELECT COUNT(*) FROM bookings").fetchall()
    try:
        yield
    finally:
        other.execute("ROLLBACK")
        other.close()


def _stored_bookings(engine: Engine) -> int:
    with engine.connect() as conn:
        return conn.execute(text("SELECT COUNT(*) FROM bookings")).scalar_one()


def _repository_errors(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [
        r
        for r in caplog.records
        if r.name == "app.bookings.repository" and r.levelno == logging.ERROR
    ]


# ---- repository ----


def test_commit_blocked_by_a_reader_raises_data_store_unavailable_and_rolls_back(
    impatient_engine: Engine, caplog: pytest.LogCaptureFixture
) -> None:
    with Session(impatient_engine) as session:
        repository = BookingRepository(session)

        with reader_lock(impatient_engine), caplog.at_level(logging.ERROR):
            booking = repository.add(USER_ID, FACILITY_ID, START, END, BookingStatus.CONFIRMED)
            repository.add_history(booking.id, None, BookingStatus.CONFIRMED, NOW, USER_ID)
            with pytest.raises(domain_errors.DataStoreUnavailable) as raised:
                repository.commit()

        assert isinstance(raised.value.__cause__, SQLAlchemyError)
        assert not session.in_transaction(), "the failed transaction must be rolled back"
        assert _repository_errors(caplog), "the failure must be logged at ERROR by the repository"

    assert _stored_bookings(impatient_engine) == 0


def test_write_blocked_by_another_writer_raises_data_store_unavailable_and_rolls_back(
    impatient_engine: Engine, caplog: pytest.LogCaptureFixture
) -> None:
    with Session(impatient_engine) as session:
        repository = BookingRepository(session)

        with writer_lock(impatient_engine), caplog.at_level(logging.ERROR):
            with pytest.raises(domain_errors.DataStoreUnavailable) as raised:
                repository.add(USER_ID, FACILITY_ID, START, END, BookingStatus.CONFIRMED)

        assert isinstance(raised.value.__cause__, SQLAlchemyError)
        assert not session.in_transaction(), "the failed transaction must be rolled back"
        assert _repository_errors(caplog), "the failure must be logged at ERROR by the repository"

        # The lock is gone: the same session works again.
        repository.add(USER_ID, FACILITY_ID, START, END, BookingStatus.CONFIRMED)
        repository.commit()

    assert _stored_bookings(impatient_engine) == 1


# ---- API ----


@pytest.fixture
def api_on_file(impatient_engine: Engine) -> Iterator[TestClient]:
    """The app as a student, with the booking service on a session of the impatient engine.

    The session is configured like the application's session_factory (expire_on_commit=False).
    """
    session = Session(impatient_engine, expire_on_commit=False)

    def _service() -> BookingService:
        return BookingService(
            repository=BookingRepository(session),
            facilities=SqlFacilityLookup(session),
            policy_for=lambda _role: FakePolicy(),
            publisher=FakePublisher([]),
            now=lambda: NOW,
        )

    app.dependency_overrides[get_booking_service] = _service
    app.dependency_overrides[get_current_user] = lambda: CurrentUser(
        id=USER_ID, role=Role.STUDENT
    )
    yield TestClient(app)
    app.dependency_overrides.clear()
    session.close()


def test_booking_while_the_database_is_locked_returns_503(
    api_on_file: TestClient, impatient_engine: Engine
) -> None:
    with reader_lock(impatient_engine):
        response = api_on_file.post(
            "/bookings",
            json={
                "facility_id": FACILITY_ID,
                "start_at": "2026-11-23T10:00:00",
                "end_at": "2026-11-23T11:00:00",
            },
        )

    assert response.status_code == 503
    assert response.json()["error"] == "DataStoreUnavailable"
    assert _stored_bookings(impatient_engine) == 0


def test_booking_succeeds_again_after_the_lock_is_released(
    api_on_file: TestClient, impatient_engine: Engine
) -> None:
    body = {
        "facility_id": FACILITY_ID,
        "start_at": "2026-11-23T10:00:00",
        "end_at": "2026-11-23T11:00:00",
    }
    with reader_lock(impatient_engine):
        api_on_file.post("/bookings", json=body)

    response = api_on_file.post("/bookings", json=body)

    assert response.status_code == 201
    assert _stored_bookings(impatient_engine) == 1
