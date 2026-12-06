"""Unit tests for BookingService.request_booking (FR-04, FR-05, FR-06, FR-08), with fakes.

The clock is fixed at Monday 23 Nov 2026 08:00 (naive UTC). Intervals are half-open [start, end).
"""

import logging
from datetime import date, datetime, timedelta, timezone

import pytest

from app.bookings.service import BookingService, ScheduleSlot
from app.core.deps import CurrentUser
from app.core.enums import BookingStatus, Role
from app.core.events import BookingCancelled, BookingConfirmed, BookingRejected
from app.core.exceptions import (
    BookingConflict,
    FacilityUnavailable,
    InvalidBookingTime,
    NotFound,
    PolicyViolation,
    UnauthorizedOperation,
)
from app.core.interfaces import FacilityInfo
from tests.bookings.fakes import (
    FakeLookup,
    FakePolicy,
    FakePublisher,
    FakeStore,
    RaisingPublisher,
    RecordingPolicyFor,
)

NOW = datetime(2026, 11, 23, 8, 0)
STUDENT = CurrentUser(id=7, role=Role.STUDENT)
LAB = FacilityInfo(id=1, capacity=30, requires_approval=False, active=True)
HALL = FacilityInfo(id=2, capacity=300, requires_approval=True, active=True)
CLOSED_ROOM = FacilityInfo(id=3, capacity=10, requires_approval=False, active=False)


def at(hour: int, minute: int = 0) -> datetime:
    """A time on Monday 23 Nov 2026."""
    return datetime(2026, 11, 23, hour, minute)


class Env:
    """A BookingService wired to fakes, with the fakes exposed for assertions.

    `now` can be moved forward by a test, and advances by `step` on every read of the clock
    (zero unless a test sets it); `publisher` can be replaced by one that fails.
    """

    def __init__(self, publisher: RaisingPublisher | None = None) -> None:
        self.now = NOW
        self.step = timedelta(0)
        self.log: list[str] = []
        self.store = FakeStore(self.log)
        self.lookup = FakeLookup([LAB, HALL, CLOSED_ROOM])
        self.policy = FakePolicy()
        self.policy_for = RecordingPolicyFor(self.policy)
        self.publisher = FakePublisher(self.log)
        self.service = BookingService(
            repository=self.store,
            facilities=self.lookup,
            policy_for=self.policy_for,
            publisher=publisher or self.publisher,
            now=self.read_clock,
        )

    def read_clock(self) -> datetime:
        """Return the current time, then move the clock forward by `step`."""
        current = self.now
        self.now += self.step
        return current


@pytest.fixture
def env() -> Env:
    return Env()


# ---- interval checks (FR-04) ----


@pytest.mark.parametrize(
    ("start", "end"),
    [(at(11), at(10)), (at(10), at(10))],
    ids=["end before start", "end == start"],
)
def test_end_not_after_start_is_invalid(env: Env, start: datetime, end: datetime) -> None:
    with pytest.raises(InvalidBookingTime):
        env.service.request_booking(STUDENT, LAB.id, start, end)

    assert env.store.bookings == {}


def test_start_in_the_past_is_invalid(env: Env) -> None:
    with pytest.raises(InvalidBookingTime):
        env.service.request_booking(STUDENT, LAB.id, at(7, 59), at(9))

    assert env.store.bookings == {}


# ---- facility checks (FR-03, FR-05) ----


def test_unknown_facility_raises_not_found(env: Env) -> None:
    with pytest.raises(NotFound):
        env.service.request_booking(STUDENT, 99, at(10), at(11))


def test_inactive_facility_is_unavailable(env: Env) -> None:
    with pytest.raises(FacilityUnavailable):
        env.service.request_booking(STUDENT, CLOSED_ROOM.id, at(10), at(11))


def test_outside_operating_hours_is_unavailable(env: Env) -> None:
    env.lookup.open = False

    with pytest.raises(FacilityUnavailable):
        env.service.request_booking(STUDENT, LAB.id, at(10), at(11))

    assert env.store.bookings == {}


def test_overlapping_a_maintenance_block_is_unavailable(env: Env) -> None:
    env.lookup.blocked = True

    with pytest.raises(FacilityUnavailable):
        env.service.request_booking(STUDENT, LAB.id, at(10), at(11))

    assert env.store.bookings == {}


# ---- role policy (FR-06) ----


def test_policy_for_the_users_role_is_called(env: Env) -> None:
    env.service.request_booking(STUDENT, LAB.id, at(10), at(11))

    assert env.policy_for.roles == [Role.STUDENT]
    assert env.policy.calls == [(STUDENT, LAB, at(10), at(11))]


def test_policy_violation_propagates_and_nothing_is_stored(env: Env) -> None:
    env.policy.violation = "Students may book at most 2 h"

    with pytest.raises(PolicyViolation):
        env.service.request_booking(STUDENT, LAB.id, at(10), at(13))

    assert env.store.bookings == {}
    assert env.publisher.events == []


# ---- non-restricted facility (FR-04, FR-05, FR-09) ----


def test_free_slot_is_confirmed_with_history_and_event_after_commit(env: Env) -> None:
    booking = env.service.request_booking(STUDENT, LAB.id, at(10), at(11))

    assert booking.status == BookingStatus.CONFIRMED
    assert (booking.user_id, booking.facility_id) == (STUDENT.id, LAB.id)
    assert (booking.start_at, booking.end_at) == (at(10), at(11))
    assert [(h.old_status, h.new_status, h.actor_id, h.changed_at) for h in env.store.history] == [
        (None, BookingStatus.CONFIRMED, STUDENT.id, NOW)
    ]
    assert env.publisher.events == [
        BookingConfirmed(
            booking_id=booking.id, user_id=STUDENT.id, facility_id=LAB.id, occurred_at=NOW
        )
    ]
    assert env.log == ["commit", "publish:BookingConfirmed"]


def test_overlapping_a_confirmed_booking_conflicts_and_publishes_nothing(env: Env) -> None:
    env.service.request_booking(STUDENT, LAB.id, at(10), at(12))
    env.log.clear()
    env.publisher.events.clear()
    other = CurrentUser(id=8, role=Role.FACULTY)

    with pytest.raises(BookingConflict):
        env.service.request_booking(other, LAB.id, at(11, 59), at(13))

    assert len(env.store.bookings) == 1
    assert env.publisher.events == []
    assert env.log == []


def test_back_to_back_with_a_confirmed_booking_is_allowed(env: Env) -> None:
    env.service.request_booking(STUDENT, LAB.id, at(10), at(12))
    other = CurrentUser(id=8, role=Role.FACULTY)

    booking = env.service.request_booking(other, LAB.id, at(12), at(13))

    assert booking.status == BookingStatus.CONFIRMED


# ---- restricted facility (FR-08) ----


def test_restricted_facility_creates_pending_with_history_and_no_event(env: Env) -> None:
    booking = env.service.request_booking(STUDENT, HALL.id, at(10), at(11))

    assert booking.status == BookingStatus.PENDING
    assert [(h.old_status, h.new_status, h.actor_id) for h in env.store.history] == [
        (None, BookingStatus.PENDING, STUDENT.id)
    ]
    assert env.publisher.events == []
    assert env.log == ["commit"]


def test_pending_requests_do_not_reserve_the_slot(env: Env) -> None:
    first = env.service.request_booking(STUDENT, HALL.id, at(10), at(11))
    other = CurrentUser(id=8, role=Role.FACULTY)

    second = env.service.request_booking(other, HALL.id, at(10), at(11))

    assert (first.status, second.status) == (BookingStatus.PENDING, BookingStatus.PENDING)


# ======== Step 3: cancellation, approval decisions (FR-07, FR-08, FR-09) ========

ADMIN = CurrentUser(id=1, role=Role.ADMIN)
OTHER_STUDENT = CurrentUser(id=8, role=Role.STUDENT)


def _reset_records(env: Env) -> None:
    env.log.clear()
    env.publisher.events.clear()
    env.store.history.clear()


# ---- cancel ----


@pytest.mark.parametrize("facility", [LAB, HALL], ids=["confirmed", "pending"])
def test_owner_cancels_own_booking_with_history_and_event_after_commit(
    env: Env, facility: FacilityInfo
) -> None:
    booking = env.service.request_booking(STUDENT, facility.id, at(10), at(11))
    old_status = booking.status
    _reset_records(env)

    cancelled = env.service.cancel(booking.id, STUDENT)

    assert cancelled.status == BookingStatus.CANCELLED
    assert [(h.old_status, h.new_status, h.actor_id) for h in env.store.history] == [
        (old_status, BookingStatus.CANCELLED, STUDENT.id)
    ]
    assert env.publisher.events == [
        BookingCancelled(
            booking_id=booking.id, user_id=STUDENT.id, facility_id=facility.id, occurred_at=NOW
        )
    ]
    assert env.log == ["commit", "publish:BookingCancelled"]


def test_cancelling_another_users_booking_looks_like_not_found(env: Env) -> None:
    booking = env.service.request_booking(STUDENT, LAB.id, at(10), at(11))
    _reset_records(env)

    with pytest.raises(NotFound):
        env.service.cancel(booking.id, OTHER_STUDENT)

    assert booking.status == BookingStatus.CONFIRMED
    assert env.publisher.events == []


def test_admin_may_cancel_any_booking(env: Env) -> None:
    booking = env.service.request_booking(STUDENT, LAB.id, at(10), at(11))
    _reset_records(env)

    cancelled = env.service.cancel(booking.id, ADMIN)

    assert cancelled.status == BookingStatus.CANCELLED
    assert env.store.history[0].actor_id == ADMIN.id


def test_cancelling_an_unknown_booking_raises_not_found(env: Env) -> None:
    with pytest.raises(NotFound):
        env.service.cancel(999, ADMIN)


@pytest.mark.parametrize("status", [BookingStatus.CANCELLED, BookingStatus.REJECTED])
def test_cancelling_a_closed_booking_conflicts(env: Env, status: BookingStatus) -> None:
    booking = env.service.request_booking(STUDENT, LAB.id, at(10), at(11))
    booking.status = status
    _reset_records(env)

    with pytest.raises(BookingConflict):
        env.service.cancel(booking.id, STUDENT)

    assert booking.status == status
    assert env.store.history == []
    assert env.publisher.events == []


# ---- confirm_pending ----


def test_confirm_pending_confirms_with_history_and_event_after_commit(env: Env) -> None:
    booking = env.service.request_booking(STUDENT, HALL.id, at(10), at(11))
    _reset_records(env)

    confirmed = env.service.confirm_pending(booking.id, ADMIN)

    assert confirmed.status == BookingStatus.CONFIRMED
    assert [(h.old_status, h.new_status, h.actor_id) for h in env.store.history] == [
        (BookingStatus.PENDING, BookingStatus.CONFIRMED, ADMIN.id)
    ]
    assert env.publisher.events == [
        BookingConfirmed(
            booking_id=booking.id, user_id=STUDENT.id, facility_id=HALL.id, occurred_at=NOW
        )
    ]
    assert env.log == ["commit", "publish:BookingConfirmed"]


def test_confirm_pending_that_now_overlaps_a_confirmed_booking_conflicts(env: Env) -> None:
    first = env.service.request_booking(STUDENT, HALL.id, at(10), at(12))
    second = env.service.request_booking(OTHER_STUDENT, HALL.id, at(11), at(13))
    env.service.confirm_pending(first.id, ADMIN)
    _reset_records(env)

    with pytest.raises(BookingConflict):
        env.service.confirm_pending(second.id, ADMIN)

    assert second.status == BookingStatus.PENDING
    assert env.store.history == []
    assert env.publisher.events == []


def test_confirm_pending_on_a_deactivated_facility_is_unavailable(env: Env) -> None:
    booking = env.service.request_booking(STUDENT, HALL.id, at(10), at(11))
    env.lookup.facilities[HALL.id] = FacilityInfo(
        id=HALL.id, capacity=300, requires_approval=True, active=False
    )

    with pytest.raises(FacilityUnavailable):
        env.service.confirm_pending(booking.id, ADMIN)

    assert booking.status == BookingStatus.PENDING


def test_confirm_pending_on_a_blocked_facility_is_unavailable(env: Env) -> None:
    booking = env.service.request_booking(STUDENT, HALL.id, at(10), at(11))
    env.lookup.blocked = True

    with pytest.raises(FacilityUnavailable):
        env.service.confirm_pending(booking.id, ADMIN)

    assert booking.status == BookingStatus.PENDING


def test_confirm_a_booking_that_is_not_pending_conflicts(env: Env) -> None:
    booking = env.service.request_booking(STUDENT, LAB.id, at(10), at(11))

    with pytest.raises(BookingConflict):
        env.service.confirm_pending(booking.id, ADMIN)


def test_confirm_an_unknown_booking_raises_not_found(env: Env) -> None:
    with pytest.raises(NotFound):
        env.service.confirm_pending(999, ADMIN)


# ---- reject_pending ----


def test_reject_pending_rejects_with_history_and_event_after_commit(env: Env) -> None:
    booking = env.service.request_booking(STUDENT, HALL.id, at(10), at(11))
    _reset_records(env)

    rejected = env.service.reject_pending(booking.id, ADMIN)

    assert rejected.status == BookingStatus.REJECTED
    assert [(h.old_status, h.new_status, h.actor_id) for h in env.store.history] == [
        (BookingStatus.PENDING, BookingStatus.REJECTED, ADMIN.id)
    ]
    assert env.publisher.events == [
        BookingRejected(
            booking_id=booking.id, user_id=STUDENT.id, facility_id=HALL.id, occurred_at=NOW
        )
    ]
    assert env.log == ["commit", "publish:BookingRejected"]


def test_reject_a_booking_that_is_not_pending_conflicts(env: Env) -> None:
    booking = env.service.request_booking(STUDENT, LAB.id, at(10), at(11))

    with pytest.raises(BookingConflict):
        env.service.reject_pending(booking.id, ADMIN)

    assert booking.status == BookingStatus.CONFIRMED


# ---- list_pending ----


def test_list_pending_returns_only_pending_bookings(env: Env) -> None:
    pending = env.service.request_booking(STUDENT, HALL.id, at(10), at(11))
    env.service.request_booking(STUDENT, LAB.id, at(10), at(11))

    assert [b.id for b in env.service.list_pending(ADMIN)] == [pending.id]


# ======== M3: inspection Major defects (INS-01, INS-03, INS-04) ========

FACULTY = CurrentUser(id=9, role=Role.FACULTY)


# ---- INS-01: a slot that has already started cannot be approved ----


def test_confirm_pending_of_a_slot_that_already_started_is_invalid(env: Env) -> None:
    booking = env.service.request_booking(STUDENT, HALL.id, at(10), at(11))
    _reset_records(env)
    env.now = at(12)

    with pytest.raises(InvalidBookingTime):
        env.service.confirm_pending(booking.id, ADMIN)

    assert booking.status == BookingStatus.PENDING
    assert env.store.history == []
    assert env.publisher.events == []
    assert env.log == []


# ---- INS-04: approval operations check the role inside the service ----


@pytest.mark.parametrize("actor", [STUDENT, FACULTY], ids=["student", "faculty"])
def test_confirm_pending_by_a_non_admin_is_unauthorized(env: Env, actor: CurrentUser) -> None:
    booking = env.service.request_booking(STUDENT, HALL.id, at(10), at(11))
    _reset_records(env)

    with pytest.raises(UnauthorizedOperation):
        env.service.confirm_pending(booking.id, actor)

    assert booking.status == BookingStatus.PENDING
    assert env.store.history == []
    assert env.publisher.events == []
    assert env.log == []


@pytest.mark.parametrize("actor", [STUDENT, FACULTY], ids=["student", "faculty"])
def test_reject_pending_by_a_non_admin_is_unauthorized(env: Env, actor: CurrentUser) -> None:
    booking = env.service.request_booking(STUDENT, HALL.id, at(10), at(11))
    _reset_records(env)

    with pytest.raises(UnauthorizedOperation):
        env.service.reject_pending(booking.id, actor)

    assert booking.status == BookingStatus.PENDING
    assert env.store.history == []
    assert env.publisher.events == []
    assert env.log == []


@pytest.mark.parametrize("actor", [STUDENT, FACULTY], ids=["student", "faculty"])
def test_list_pending_by_a_non_admin_is_unauthorized(env: Env, actor: CurrentUser) -> None:
    env.service.request_booking(STUDENT, HALL.id, at(10), at(11))

    with pytest.raises(UnauthorizedOperation):
        env.service.list_pending(actor)


# ---- INS-03: a failing publisher must not turn a committed change into an error ----


def _service_errors(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [
        r
        for r in caplog.records
        if r.name == "app.bookings.service" and r.levelno == logging.ERROR
    ]


def test_request_booking_returns_the_committed_booking_when_the_publisher_raises(
    caplog: pytest.LogCaptureFixture,
) -> None:
    env = Env(publisher=RaisingPublisher())

    with caplog.at_level(logging.ERROR):
        booking = env.service.request_booking(STUDENT, LAB.id, at(10), at(11))

    assert booking.status == BookingStatus.CONFIRMED
    assert env.store.bookings[booking.id].status == BookingStatus.CONFIRMED
    assert env.log == ["commit"]
    assert _service_errors(caplog), "the failed publish must be logged at ERROR by the service"


def test_confirm_pending_returns_the_committed_booking_when_the_publisher_raises(
    caplog: pytest.LogCaptureFixture,
) -> None:
    env = Env(publisher=RaisingPublisher())
    booking = env.service.request_booking(STUDENT, HALL.id, at(10), at(11))
    _reset_records(env)

    with caplog.at_level(logging.ERROR):
        confirmed = env.service.confirm_pending(booking.id, ADMIN)

    assert confirmed.status == BookingStatus.CONFIRMED
    assert env.store.bookings[booking.id].status == BookingStatus.CONFIRMED
    assert [(h.old_status, h.new_status) for h in env.store.history] == [
        (BookingStatus.PENDING, BookingStatus.CONFIRMED)
    ]
    assert env.log == ["commit"]
    assert _service_errors(caplog), "the failed publish must be logged at ERROR by the service"


# ======== M3: inspection Minor defects and untested branches (INS-07, 09, 10, 13, 15) ========

# ---- INS-13: branches no test reached ----


def test_confirm_pending_outside_operating_hours_is_unavailable(env: Env) -> None:
    booking = env.service.request_booking(STUDENT, HALL.id, at(10), at(11))
    _reset_records(env)
    env.lookup.open = False

    with pytest.raises(FacilityUnavailable):
        env.service.confirm_pending(booking.id, ADMIN)

    assert booking.status == BookingStatus.PENDING
    assert env.store.history == []
    assert env.publisher.events == []


def test_reject_an_unknown_booking_raises_not_found(env: Env) -> None:
    with pytest.raises(NotFound):
        env.service.reject_pending(999, ADMIN)


def test_history_is_visible_to_the_owner_and_an_admin_only(env: Env) -> None:
    booking = env.service.request_booking(STUDENT, LAB.id, at(10), at(11))
    env.service.cancel(booking.id, STUDENT)
    expected = [(None, BookingStatus.CONFIRMED), (BookingStatus.CONFIRMED, BookingStatus.CANCELLED)]

    for actor in (STUDENT, ADMIN):
        rows = env.service.history(booking.id, actor)
        assert [(h.old_status, h.new_status) for h in rows] == expected
    with pytest.raises(NotFound):
        env.service.history(booking.id, OTHER_STUDENT)


def test_history_of_an_unknown_booking_raises_not_found(env: Env) -> None:
    with pytest.raises(NotFound):
        env.service.history(999, ADMIN)


def test_schedule_lists_confirmed_bookings_of_that_day_and_hides_other_users(env: Env) -> None:
    mine = env.service.request_booking(STUDENT, LAB.id, at(10), at(11))
    theirs = env.service.request_booking(OTHER_STUDENT, LAB.id, at(12), at(13))
    cancelled = env.service.request_booking(STUDENT, LAB.id, at(14), at(15))
    env.service.cancel(cancelled.id, STUDENT)
    env.service.request_booking(STUDENT, HALL.id, at(16), at(17))  # PENDING, another facility
    day = date(2026, 11, 23)

    assert env.service.schedule(LAB.id, day, STUDENT) == [
        ScheduleSlot(at(10), at(11), mine.id, STUDENT.id),
        ScheduleSlot(at(12), at(13), None, None),
    ]
    assert env.service.schedule(LAB.id, day, ADMIN) == [
        ScheduleSlot(at(10), at(11), mine.id, STUDENT.id),
        ScheduleSlot(at(12), at(13), theirs.id, OTHER_STUDENT.id),
    ]
    assert env.service.schedule(LAB.id, date(2026, 11, 24), ADMIN) == []


# ---- INS-07: the status change goes through the store ----


def test_every_status_change_is_written_through_the_store(env: Env) -> None:
    confirmed = env.service.request_booking(STUDENT, LAB.id, at(10), at(11))
    approved = env.service.request_booking(STUDENT, HALL.id, at(10), at(11))
    rejected = env.service.request_booking(STUDENT, HALL.id, at(12), at(13))

    env.service.cancel(confirmed.id, STUDENT)
    env.service.confirm_pending(approved.id, ADMIN)
    env.service.reject_pending(rejected.id, ADMIN)

    assert env.store.status_changes == [
        (confirmed.id, BookingStatus.CANCELLED),
        (approved.id, BookingStatus.CONFIRMED),
        (rejected.id, BookingStatus.REJECTED),
    ]


# ---- INS-09: one clock reading per change ----


def test_new_booking_history_and_event_carry_the_same_time(env: Env) -> None:
    env.step = timedelta(seconds=1)

    env.service.request_booking(STUDENT, LAB.id, at(10), at(11))

    assert env.store.history[0].changed_at == env.publisher.events[0].occurred_at


@pytest.mark.parametrize("change", ["cancel", "confirm", "reject"])
def test_status_change_history_and_event_carry_the_same_time(env: Env, change: str) -> None:
    facility = LAB if change == "cancel" else HALL
    booking = env.service.request_booking(STUDENT, facility.id, at(10), at(11))
    _reset_records(env)
    env.step = timedelta(seconds=1)

    if change == "cancel":
        env.service.cancel(booking.id, STUDENT)
    elif change == "confirm":
        env.service.confirm_pending(booking.id, ADMIN)
    else:
        env.service.reject_pending(booking.id, ADMIN)

    assert env.store.history[0].changed_at == env.publisher.events[0].occurred_at


# ---- INS-10: timezone-aware datetimes from any caller ----

PKT = timezone(timedelta(hours=5))


def test_timezone_aware_request_is_converted_to_naive_utc(env: Env) -> None:
    start = datetime(2026, 11, 23, 15, 0, tzinfo=PKT)
    end = datetime(2026, 11, 23, 16, 0, tzinfo=PKT)

    booking = env.service.request_booking(STUDENT, LAB.id, start, end)

    assert (booking.start_at, booking.end_at) == (at(10), at(11))
    assert env.policy.calls == [(STUDENT, LAB, at(10), at(11))]


def test_timezone_aware_request_in_the_past_is_invalid_not_a_type_error(env: Env) -> None:
    start = datetime(2026, 11, 23, 12, 0, tzinfo=PKT)  # 07:00 UTC, one hour before NOW
    end = datetime(2026, 11, 23, 14, 0, tzinfo=PKT)

    with pytest.raises(InvalidBookingTime):
        env.service.request_booking(STUDENT, LAB.id, start, end)


# ---- INS-15: cancel allows only PENDING and CONFIRMED ----


def test_cancelling_a_booking_in_a_status_added_later_conflicts(env: Env) -> None:
    booking = env.service.request_booking(STUDENT, LAB.id, at(10), at(11))
    booking.status = "EXPIRED"  # type: ignore[assignment]  # a status this code does not know
    _reset_records(env)

    with pytest.raises(BookingConflict):
        env.service.cancel(booking.id, STUDENT)

    assert booking.status == "EXPIRED"
    assert env.store.history == []
    assert env.publisher.events == []


# ======== FR-07: reschedule ========


@pytest.fixture
def rs(env: Env) -> Env:
    """The usual environment, with the users' roles known to the store."""
    env.store.roles = {
        STUDENT.id: Role.STUDENT,
        OTHER_STUDENT.id: Role.STUDENT,
        FACULTY.id: Role.FACULTY,
        ADMIN.id: Role.ADMIN,
    }
    return env


def _confirmed(env: Env, start: datetime, end: datetime, user: CurrentUser = STUDENT) -> int:
    booking = env.service.request_booking(user, LAB.id, start, end)
    _reset_records(env)
    env.store.status_changes.clear()
    env.policy.calls.clear()
    env.policy_for.roles.clear()
    return booking.id


def test_owner_moves_a_confirmed_booking_to_a_free_slot(rs: Env) -> None:
    booking_id = _confirmed(rs, at(10), at(11))

    moved = rs.service.reschedule(booking_id, STUDENT, at(14), at(15))

    assert (moved.id, moved.status) == (booking_id, BookingStatus.CONFIRMED)
    assert (moved.start_at, moved.end_at) == (at(14), at(15))
    assert rs.store.moves == [(booking_id, at(14), at(15))]
    assert [(h.old_status, h.new_status, h.actor_id, h.changed_at) for h in rs.store.history] == [
        (BookingStatus.CONFIRMED, BookingStatus.CONFIRMED, STUDENT.id, NOW)
    ]
    assert rs.publisher.events == [
        BookingConfirmed(
            booking_id=booking_id, user_id=STUDENT.id, facility_id=LAB.id, occurred_at=NOW
        )
    ]
    assert rs.log == ["commit", "publish:BookingConfirmed"]


def test_moving_onto_a_slot_that_overlaps_only_itself_is_allowed(rs: Env) -> None:
    booking_id = _confirmed(rs, at(10), at(12))

    moved = rs.service.reschedule(booking_id, STUDENT, at(11), at(13))

    assert (moved.start_at, moved.end_at, moved.status) == (
        at(11),
        at(13),
        BookingStatus.CONFIRMED,
    )


def test_moving_onto_another_confirmed_booking_conflicts_and_changes_nothing(rs: Env) -> None:
    _confirmed(rs, at(12), at(13), OTHER_STUDENT)
    booking_id = _confirmed(rs, at(10), at(11))

    with pytest.raises(BookingConflict):
        rs.service.reschedule(booking_id, STUDENT, at(12, 30), at(13, 30))

    booking = rs.store.bookings[booking_id]
    assert (booking.start_at, booking.end_at, booking.status) == (
        at(10),
        at(11),
        BookingStatus.CONFIRMED,
    )
    assert rs.store.history == []
    assert rs.log == []


def test_rescheduling_another_users_booking_looks_like_not_found(rs: Env) -> None:
    booking_id = _confirmed(rs, at(10), at(11))

    with pytest.raises(NotFound):
        rs.service.reschedule(booking_id, OTHER_STUDENT, at(14), at(15))

    assert rs.store.moves == []


def test_rescheduling_an_unknown_booking_raises_not_found(rs: Env) -> None:
    with pytest.raises(NotFound):
        rs.service.reschedule(999, ADMIN, at(14), at(15))


def test_admin_reschedules_under_the_owners_role_policy(rs: Env) -> None:
    booking_id = _confirmed(rs, at(10), at(11))

    moved = rs.service.reschedule(booking_id, ADMIN, at(14), at(15))

    assert moved.status == BookingStatus.CONFIRMED
    assert rs.policy_for.roles == [Role.STUDENT]
    assert rs.policy.calls == [(STUDENT, LAB, at(14), at(15))]
    assert rs.store.history[0].actor_id == ADMIN.id


@pytest.mark.parametrize("status", [BookingStatus.CANCELLED, BookingStatus.REJECTED])
def test_rescheduling_a_closed_booking_conflicts(rs: Env, status: BookingStatus) -> None:
    booking_id = _confirmed(rs, at(10), at(11))
    rs.store.bookings[booking_id].status = status

    with pytest.raises(BookingConflict):
        rs.service.reschedule(booking_id, STUDENT, at(14), at(15))

    assert rs.store.moves == []
    assert rs.store.history == []


@pytest.mark.parametrize(
    ("start", "end"),
    [(at(7), at(9)), (at(15), at(14)), (at(14), at(14))],
    ids=["starts in the past", "end before start", "end == start"],
)
def test_rescheduling_to_an_invalid_interval_is_invalid(
    rs: Env, start: datetime, end: datetime
) -> None:
    booking_id = _confirmed(rs, at(10), at(11))

    with pytest.raises(InvalidBookingTime):
        rs.service.reschedule(booking_id, STUDENT, start, end)

    assert rs.store.moves == []


def test_rescheduling_outside_operating_hours_is_unavailable(rs: Env) -> None:
    booking_id = _confirmed(rs, at(10), at(11))
    rs.lookup.open = False

    with pytest.raises(FacilityUnavailable):
        rs.service.reschedule(booking_id, STUDENT, at(14), at(15))

    assert rs.store.moves == []


def test_rescheduling_against_the_role_policy_is_refused(rs: Env) -> None:
    booking_id = _confirmed(rs, at(10), at(11))
    rs.policy.violation = "Students may book at most 2 h"

    with pytest.raises(PolicyViolation):
        rs.service.reschedule(booking_id, STUDENT, at(14), at(17))

    assert rs.store.moves == []
    assert rs.log == []


def test_rescheduling_on_a_restricted_facility_needs_approval_again(rs: Env) -> None:
    pending = rs.service.request_booking(STUDENT, HALL.id, at(10), at(11))
    rs.service.confirm_pending(pending.id, ADMIN)
    _reset_records(rs)

    moved = rs.service.reschedule(pending.id, STUDENT, at(14), at(15))

    assert moved.status == BookingStatus.PENDING
    assert [(h.old_status, h.new_status) for h in rs.store.history] == [
        (BookingStatus.CONFIRMED, BookingStatus.PENDING)
    ]
    assert rs.publisher.events == []
    assert rs.log == ["commit"]


def test_rescheduling_accepts_timezone_aware_datetimes(rs: Env) -> None:
    booking_id = _confirmed(rs, at(10), at(11))

    moved = rs.service.reschedule(
        booking_id,
        STUDENT,
        datetime(2026, 11, 23, 19, 0, tzinfo=PKT),
        datetime(2026, 11, 23, 20, 0, tzinfo=PKT),
    )

    assert (moved.start_at, moved.end_at) == (at(14), at(15))
