"""Concurrency tests for booking confirmation (QR-03, risk R1).

100 different slots; for each, two threads released together by a Barrier request the same slot,
each with its own session on a file database and a real BookingRepository. The BEGIN IMMEDIATE
recipe in app/core/db.py makes the overlap check and the insert one locked transaction, so exactly
one request per slot may be confirmed.
"""

import threading
from datetime import datetime, timedelta

from sqlalchemy import text
from sqlalchemy.orm import Session, sessionmaker

from app.bookings.repository import BookingRepository
from app.bookings.service import BookingService
from app.core.deps import CurrentUser
from app.core.enums import BookingStatus, Role
from app.core.exceptions import BookingConflict
from app.core.interfaces import FacilityInfo
from app.facilities.models import Facility
from app.users.models import User
from tests.bookings.fakes import FakeLookup, FakePolicy, FakePublisher

NOW = datetime(2026, 11, 23, 8, 0)
SLOTS = 100


def _seed(factory: sessionmaker[Session]) -> FacilityInfo:
    with factory() as session:
        session.add_all(
            [
                User(id=1, name="A", email="a@example.com", role=Role.STUDENT, password_hash="x"),
                User(id=2, name="B", email="b@example.com", role=Role.STUDENT, password_hash="x"),
            ]
        )
        facility = Facility(name="Lab", capacity=30, requires_approval=False, active=True)
        session.add(facility)
        session.commit()
        return FacilityInfo(id=facility.id, capacity=30, requires_approval=False, active=True)


def _request(
    factory: sessionmaker[Session],
    facility: FacilityInfo,
    user: CurrentUser,
    start: datetime,
    barrier: threading.Barrier,
    results: list[str],
) -> None:
    barrier.wait()
    with factory() as session:
        service = BookingService(
            repository=BookingRepository(session),
            facilities=FakeLookup([facility]),
            policy_for=lambda _role: FakePolicy(),
            publisher=FakePublisher([]),
            now=lambda: NOW,
        )
        try:
            service.request_booking(user, facility.id, start, start + timedelta(hours=1))
            results.append("CONFIRMED")
        except BookingConflict:
            results.append("conflict")


def test_competing_requests_confirm_exactly_one_booking_per_slot(
    session_factory_file: sessionmaker[Session],
) -> None:
    facility = _seed(session_factory_file)
    users = [CurrentUser(id=1, role=Role.STUDENT), CurrentUser(id=2, role=Role.STUDENT)]
    outcomes = []

    for slot in range(SLOTS):
        start = datetime(2026, 11, 23, 10, 0) + timedelta(days=slot)
        barrier = threading.Barrier(2)
        results: list[str] = []
        threads = [
            threading.Thread(
                target=_request,
                args=(session_factory_file, facility, user, start, barrier, results),
            )
            for user in users
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=30)
        outcomes.append(sorted(results))

    assert outcomes == [["CONFIRMED", "conflict"]] * SLOTS
    with session_factory_file() as session:
        confirmed = session.execute(
            text("SELECT COUNT(*) FROM bookings WHERE status = 'CONFIRMED'")
        ).scalar_one()
        overlapping_pairs = session.execute(
            text(
                "SELECT COUNT(*) FROM bookings a JOIN bookings b "
                "ON a.id < b.id AND a.facility_id = b.facility_id "
                "AND a.start_at < b.end_at AND b.start_at < a.end_at "
                "WHERE a.status = 'CONFIRMED' AND b.status = 'CONFIRMED'"
            )
        ).scalar_one()
    assert confirmed == SLOTS
    assert overlapping_pairs == 0


# ======== M3: an approval races a direct request for the same slot (INS-12) ========
#
# The facility stopped being restricted while requests were still PENDING, so for each slot an
# administrator approving the PENDING booking competes with another user requesting the slot
# directly. Both paths do their overlap check and their write in one BEGIN IMMEDIATE transaction,
# so exactly one of them may end up CONFIRMED.

ADMIN = CurrentUser(id=3, role=Role.ADMIN)


def _service(session: Session, facility: FacilityInfo) -> BookingService:
    return BookingService(
        repository=BookingRepository(session),
        facilities=FakeLookup([facility]),
        policy_for=lambda _role: FakePolicy(),
        publisher=FakePublisher([]),
        now=lambda: NOW,
    )


def _seed_pending(factory: sessionmaker[Session], facility: FacilityInfo) -> list[int]:
    """One PENDING booking of user 1 per slot; returns their ids in slot order."""
    with factory() as session:
        session.add(User(id=3, name="C", email="c@example.com", role=Role.ADMIN, password_hash="x"))
        session.flush()
        repository = BookingRepository(session)
        ids = []
        for slot in range(SLOTS):
            start = datetime(2026, 11, 23, 10, 0) + timedelta(days=slot)
            booking = repository.add(
                1, facility.id, start, start + timedelta(hours=1), BookingStatus.PENDING
            )
            repository.add_history(booking.id, None, BookingStatus.PENDING, NOW, 1)
            ids.append(booking.id)
        repository.commit()
        return ids


def _approve(
    factory: sessionmaker[Session],
    facility: FacilityInfo,
    booking_id: int,
    barrier: threading.Barrier,
    results: list[str],
) -> None:
    barrier.wait()
    with factory() as session:
        try:
            _service(session, facility).confirm_pending(booking_id, ADMIN)
            results.append("approved")
        except BookingConflict:
            results.append("conflict")


def _request_directly(
    factory: sessionmaker[Session],
    facility: FacilityInfo,
    start: datetime,
    barrier: threading.Barrier,
    results: list[str],
) -> None:
    barrier.wait()
    with factory() as session:
        try:
            _service(session, facility).request_booking(
                CurrentUser(id=2, role=Role.STUDENT), facility.id, start, start + timedelta(hours=1)
            )
            results.append("requested")
        except BookingConflict:
            results.append("conflict")


def test_approval_racing_a_direct_request_confirms_exactly_one_booking_per_slot(
    session_factory_file: sessionmaker[Session],
) -> None:
    facility = _seed(session_factory_file)
    pending_ids = _seed_pending(session_factory_file, facility)
    outcomes = []

    for slot, booking_id in enumerate(pending_ids):
        start = datetime(2026, 11, 23, 10, 0) + timedelta(days=slot)
        barrier = threading.Barrier(2)
        results: list[str] = []
        threads = [
            threading.Thread(
                target=_approve,
                args=(session_factory_file, facility, booking_id, barrier, results),
            ),
            threading.Thread(
                target=_request_directly,
                args=(session_factory_file, facility, start, barrier, results),
            ),
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=30)
        outcomes.append(sorted(results))

    assert all(
        outcome in (["approved", "conflict"], ["conflict", "requested"]) for outcome in outcomes
    ), outcomes
    with session_factory_file() as session:
        confirmed = session.execute(
            text("SELECT COUNT(*) FROM bookings WHERE status = 'CONFIRMED'")
        ).scalar_one()
        overlapping_pairs = session.execute(
            text(
                "SELECT COUNT(*) FROM bookings a JOIN bookings b "
                "ON a.id < b.id AND a.facility_id = b.facility_id "
                "AND a.start_at < b.end_at AND b.start_at < a.end_at "
                "WHERE a.status = 'CONFIRMED' AND b.status = 'CONFIRMED'"
            )
        ).scalar_one()
    assert confirmed == SLOTS
    assert overlapping_pairs == 0


# ======== FR-07: a reschedule races a new request for the same free slot ========
#
# For each slot, user 1 moves an existing CONFIRMED booking (on day `slot`, 08:00) to 10:00 the
# same day while user 2 requests 10:00 directly. Exactly one of them may hold 10:00.


def _seed_confirmed(factory: sessionmaker[Session], facility: FacilityInfo) -> list[int]:
    """One CONFIRMED 08:00-09:00 booking of user 1 per slot; returns their ids in slot order."""
    with factory() as session:
        repository = BookingRepository(session)
        ids = []
        for slot in range(SLOTS):
            start = datetime(2026, 11, 23, 8, 0) + timedelta(days=slot)
            booking = repository.add(
                1, facility.id, start, start + timedelta(hours=1), BookingStatus.CONFIRMED
            )
            repository.add_history(booking.id, None, BookingStatus.CONFIRMED, NOW, 1)
            ids.append(booking.id)
        repository.commit()
        return ids


def _move(
    factory: sessionmaker[Session],
    facility: FacilityInfo,
    booking_id: int,
    start: datetime,
    barrier: threading.Barrier,
    results: list[str],
) -> None:
    barrier.wait()
    with factory() as session:
        try:
            _service(session, facility).reschedule(
                booking_id, CurrentUser(id=1, role=Role.STUDENT), start, start + timedelta(hours=1)
            )
            results.append("moved")
        except BookingConflict:
            results.append("conflict")


def test_reschedule_racing_a_new_request_lets_exactly_one_take_the_slot(
    session_factory_file: sessionmaker[Session],
) -> None:
    facility = _seed(session_factory_file)
    booking_ids = _seed_confirmed(session_factory_file, facility)
    outcomes = []

    for slot, booking_id in enumerate(booking_ids):
        start = datetime(2026, 11, 23, 10, 0) + timedelta(days=slot)
        barrier = threading.Barrier(2)
        results: list[str] = []
        threads = [
            threading.Thread(
                target=_move,
                args=(session_factory_file, facility, booking_id, start, barrier, results),
            ),
            threading.Thread(
                target=_request_directly,
                args=(session_factory_file, facility, start, barrier, results),
            ),
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=30)
        outcomes.append(sorted(results))

    assert all(
        outcome in (["conflict", "moved"], ["conflict", "requested"]) for outcome in outcomes
    ), outcomes
    with session_factory_file() as session:
        at_ten = session.execute(
            text(
                "SELECT COUNT(*) FROM bookings "
                "WHERE status = 'CONFIRMED' AND time(start_at) = '10:00:00'"
            )
        ).scalar_one()
        overlapping_pairs = session.execute(
            text(
                "SELECT COUNT(*) FROM bookings a JOIN bookings b "
                "ON a.id < b.id AND a.facility_id = b.facility_id "
                "AND a.start_at < b.end_at AND b.start_at < a.end_at "
                "WHERE a.status = 'CONFIRMED' AND b.status = 'CONFIRMED'"
            )
        ).scalar_one()
    assert at_ten == SLOTS
    assert overlapping_pairs == 0
