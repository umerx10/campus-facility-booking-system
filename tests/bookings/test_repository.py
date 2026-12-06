"""BookingRepository against the real database (INS-11, INS-14, INS-07).

The overlap rule is half-open: [start, end) overlaps a booking when
`booking.start_at < end and start < booking.end_at`. These tests pin both comparisons on the real
SQL, so changing either `<` to `<=` fails a "touching" case.
"""

from datetime import date, datetime

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.bookings.models import Booking
from app.bookings.repository import BookingRepository
from app.core.enums import BookingStatus, Role
from app.facilities.models import Facility
from app.users.models import User

USER_ID, LAB_ID, GYM_ID = 1, 1, 2


def at(hour: int, minute: int = 0, day: int = 23) -> datetime:
    """A time in November 2026 (the 23rd unless `day` is given)."""
    return datetime(2026, 11, day, hour, minute)


@pytest.fixture
def repository(db_session: Session) -> BookingRepository:
    """A repository on a database that holds one user and two facilities."""
    db_session.add(
        User(id=USER_ID, name="S", email="s@example.com", role=Role.STUDENT, password_hash="x")
    )
    db_session.add_all(
        [
            Facility(id=LAB_ID, name="Lab", capacity=30, requires_approval=False, active=True),
            Facility(id=GYM_ID, name="Gym", capacity=50, requires_approval=False, active=True),
        ]
    )
    db_session.flush()
    return BookingRepository(db_session)


def _add(
    repository: BookingRepository,
    start: datetime,
    end: datetime,
    status: BookingStatus = BookingStatus.CONFIRMED,
    facility_id: int = LAB_ID,
) -> int:
    return repository.add(USER_ID, facility_id, start, end, status).id


# ---- INS-11: overlap boundaries, existing CONFIRMED booking 10:00-12:00 ----


@pytest.mark.parametrize(
    ("start", "end"),
    [(at(8), at(10)), (at(12), at(14))],
    ids=["ends when it starts", "starts when it ends"],
)
def test_touching_intervals_do_not_overlap(
    repository: BookingRepository, start: datetime, end: datetime
) -> None:
    _add(repository, at(10), at(12))

    assert repository.find_confirmed_overlaps(LAB_ID, start, end) == []


@pytest.mark.parametrize(
    ("start", "end"),
    [
        (at(10), at(12)),
        (at(10, 30), at(11, 30)),
        (at(9), at(13)),
        (at(9), at(10, 1)),
        (at(11, 59), at(13)),
    ],
    ids=["equal", "inside", "containing", "one minute into the start", "one minute before the end"],
)
def test_intersecting_intervals_overlap(
    repository: BookingRepository, start: datetime, end: datetime
) -> None:
    booking_id = _add(repository, at(10), at(12))

    assert [b.id for b in repository.find_confirmed_overlaps(LAB_ID, start, end)] == [booking_id]


@pytest.mark.parametrize(
    "status", [BookingStatus.PENDING, BookingStatus.CANCELLED, BookingStatus.REJECTED]
)
def test_only_confirmed_bookings_count_as_overlaps(
    repository: BookingRepository, status: BookingStatus
) -> None:
    _add(repository, at(10), at(12), status)

    assert repository.find_confirmed_overlaps(LAB_ID, at(10), at(12)) == []


def test_overlaps_are_per_facility(repository: BookingRepository) -> None:
    _add(repository, at(10), at(12), facility_id=GYM_ID)

    assert repository.find_confirmed_overlaps(LAB_ID, at(10), at(12)) == []


def test_exclude_id_leaves_out_that_confirmed_booking_only(repository: BookingRepository) -> None:
    moved = _add(repository, at(10), at(12))
    other = _add(repository, at(12), at(14))

    found = repository.find_confirmed_overlaps(LAB_ID, at(11), at(13), exclude_id=moved)

    assert [b.id for b in found] == [other]


# ---- INS-14: the day of a schedule is [00:00, next 00:00) ----


def test_booking_ending_at_midnight_belongs_to_the_day_before_only(
    repository: BookingRepository,
) -> None:
    booking_id = _add(repository, at(22, day=23), at(0, day=24))

    assert [b.id for b in repository.confirmed_on(LAB_ID, date(2026, 11, 23))] == [booking_id]
    assert repository.confirmed_on(LAB_ID, date(2026, 11, 24)) == []


def test_booking_starting_at_midnight_belongs_to_that_day_only(
    repository: BookingRepository,
) -> None:
    booking_id = _add(repository, at(0, day=24), at(2, day=24))

    assert repository.confirmed_on(LAB_ID, date(2026, 11, 23)) == []
    assert [b.id for b in repository.confirmed_on(LAB_ID, date(2026, 11, 24))] == [booking_id]


def test_booking_across_midnight_is_listed_on_both_days(repository: BookingRepository) -> None:
    booking_id = _add(repository, at(23, day=23), at(1, day=24))

    assert [b.id for b in repository.confirmed_on(LAB_ID, date(2026, 11, 23))] == [booking_id]
    assert [b.id for b in repository.confirmed_on(LAB_ID, date(2026, 11, 24))] == [booking_id]


def test_confirmed_on_is_ordered_by_start_and_skips_other_statuses(
    repository: BookingRepository,
) -> None:
    late = _add(repository, at(14), at(15))
    early = _add(repository, at(9), at(10))
    _add(repository, at(11), at(12), BookingStatus.PENDING)

    assert [b.id for b in repository.confirmed_on(LAB_ID, date(2026, 11, 23))] == [early, late]


# ---- INS-07: the store writes a status change itself ----


def test_set_status_writes_the_new_status_to_the_database(
    repository: BookingRepository, db_session: Session
) -> None:
    booking = repository.add(USER_ID, LAB_ID, at(10), at(12), BookingStatus.PENDING)

    repository.set_status(booking, BookingStatus.CONFIRMED)

    stored = db_session.execute(
        text("SELECT status FROM bookings WHERE id = :id"), {"id": booking.id}
    ).scalar_one()
    assert booking.status == BookingStatus.CONFIRMED
    assert stored == "CONFIRMED"


# ---- FR-07: what reschedule needs from the store ----


def test_set_interval_writes_the_new_times_to_the_database(
    repository: BookingRepository, db_session: Session
) -> None:
    booking = repository.add(USER_ID, LAB_ID, at(10), at(12), BookingStatus.CONFIRMED)

    repository.set_interval(booking, at(14), at(15))

    db_session.expire_all()
    stored = db_session.get(Booking, booking.id)
    assert stored is not None
    assert (stored.start_at, stored.end_at) == (at(14), at(15))


def test_user_role_reads_the_owners_role(repository: BookingRepository) -> None:
    assert repository.user_role(USER_ID) == Role.STUDENT
