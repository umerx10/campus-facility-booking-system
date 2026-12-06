"""Business logic for bookings: request, cancel, approve, reject (FR-04 to FR-09).

BookingService receives everything it depends on through its constructor, typed with Protocols
(Dependency Inversion): its own repository, the facility lookup, the role policies (Strategy), the
event publisher (Observer) and a clock, so unit tests pass fakes and a fixed "now".

Rules agreed in the M2 team plan:
- A request for a restricted facility is stored as PENDING and does not reserve the slot.
- Every status change writes a history row in the same transaction as the change.
- Events are published only after the commit; creating a PENDING booking publishes nothing.
  The event is built from the booking before the commit, so nothing reads the database after it.
- Invalid state transitions (cancel a closed booking, decide a non-pending one) raise
  BookingConflict. Another user's booking gives the same NotFound as a missing one.
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Protocol

from app.bookings.models import Booking, BookingHistory
from app.core.deps import CurrentUser
from app.core.enums import BookingStatus, Role
from app.core.events import BookingCancelled, BookingConfirmed, BookingEvent, BookingRejected
from app.core.exceptions import (
    BookingConflict,
    FacilityUnavailable,
    InvalidBookingTime,
    NotFound,
    UnauthorizedOperation,
)
from app.core.interfaces import BookingPolicy, EventPublisher, FacilityInfo, FacilityLookup


class BookingRepositoryProtocol(Protocol):
    """What the service needs from storage (implemented by BookingRepository)."""

    def add(
        self,
        user_id: int,
        facility_id: int,
        start: datetime,
        end: datetime,
        status: BookingStatus,
    ) -> Booking:
        """Stage a new booking and return it with its id."""

    def get(self, booking_id: int) -> Booking | None:
        """Return the booking or None."""

    def set_status(self, booking: Booking, status: BookingStatus) -> None:
        """Stage the booking's new status."""

    def set_interval(self, booking: Booking, start: datetime, end: datetime) -> None:
        """Stage the booking's new [start, end)."""

    def user_role(self, user_id: int) -> Role:
        """Return the role of the user (the booking's owner)."""

    def find_confirmed_overlaps(
        self, facility_id: int, start: datetime, end: datetime, exclude_id: int | None = None
    ) -> list[Booking]:
        """Return CONFIRMED bookings that overlap [start, end)."""

    def add_history(
        self,
        booking_id: int,
        old_status: BookingStatus | None,
        new_status: BookingStatus,
        changed_at: datetime,
        actor_id: int,
    ) -> None:
        """Stage one status-change row."""

    def history_for(self, booking_id: int) -> list[BookingHistory]:
        """Return the booking's status changes, oldest first."""

    def list_for_user(self, user_id: int) -> list[Booking]:
        """Return the user's bookings."""

    def list_pending(self) -> list[Booking]:
        """Return the PENDING bookings."""

    def confirmed_on(self, facility_id: int, day: date) -> list[Booking]:
        """Return the facility's CONFIRMED bookings on that day."""

    def commit(self) -> None:
        """Commit the current transaction."""


logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ScheduleSlot:
    """One CONFIRMED booking in a facility's schedule, as a particular caller may see it.

    Everyone sees when the facility is taken. `id` and `user_id` are filled only for the caller's
    own bookings and for an administrator; for anyone else's booking they are None.
    """

    start_at: datetime
    end_at: datetime
    id: int | None = None
    user_id: int | None = None


# The open statuses: a booking in one of them may still be cancelled or rescheduled.
CANCELLABLE_STATUSES = frozenset({BookingStatus.PENDING, BookingStatus.CONFIRMED})


def to_naive_utc(value: datetime) -> datetime:
    """Return the datetime as naive UTC, the form CFBS stores; a naive value is taken as UTC."""
    if value.tzinfo is None:
        return value
    return value.astimezone(UTC).replace(tzinfo=None)


class BookingService:
    """Creates, cancels and decides bookings; every change is one transaction with its history."""

    def __init__(
        self,
        *,
        repository: BookingRepositoryProtocol,
        facilities: FacilityLookup,
        policy_for: Callable[[Role], BookingPolicy],
        publisher: EventPublisher,
        now: Callable[[], datetime],
    ) -> None:
        self._repository = repository
        self._facilities = facilities
        self._policy_for = policy_for
        self._publisher = publisher
        self._now = now

    def request_booking(
        self, user: CurrentUser, facility_id: int, start: datetime, end: datetime
    ) -> Booking:
        """Request [start, end) for the user and return the booking.

        Restricted facilities give a PENDING booking (no overlap check, nothing published); others
        give a CONFIRMED booking after the overlap check, then BookingConfirmed after the commit.
        """
        now = self._now()
        start, end = to_naive_utc(start), to_naive_utc(end)
        self._check_interval(start, end, now)
        facility = self._facilities.get_facility(facility_id)
        self._check_available(facility, start, end)
        self._policy_for(user.role).validate(user, facility, start, end)
        confirmed = not facility.requires_approval
        if confirmed:
            self._check_no_conflict(facility_id, start, end)
        status = BookingStatus.CONFIRMED if confirmed else BookingStatus.PENDING
        booking = self._repository.add(user.id, facility_id, start, end, status)
        self._repository.add_history(booking.id, None, status, now, user.id)
        self._commit_then_publish(booking, BookingConfirmed if confirmed else None, now)
        return booking

    def cancel(self, booking_id: int, actor: CurrentUser) -> Booking:
        """Cancel a PENDING or CONFIRMED booking of the actor (an admin may cancel any)."""
        booking = self._get_visible(booking_id, actor)
        if booking.status not in CANCELLABLE_STATUSES:
            raise BookingConflict(
                f"Booking {booking_id} is {booking.status} and cannot be cancelled"
            )
        return self._change_status(
            booking, BookingStatus.CANCELLED, actor, BookingCancelled, self._now()
        )

    def reschedule(
        self, booking_id: int, actor: CurrentUser, start: datetime, end: datetime
    ) -> Booking:
        """Move an open booking to [start, end) in one transaction (FR-07).

        The owner or an administrator may move it. The new slot passes the same checks as a new
        request, under the owner's role policy; the overlap check leaves out the booking itself.
        A restricted facility sends the booking back to PENDING (nothing published); otherwise it
        stays CONFIRMED and BookingConfirmed is published after the commit.
        """
        now = self._now()
        start, end = to_naive_utc(start), to_naive_utc(end)
        booking = self._get_visible(booking_id, actor)
        if booking.status not in CANCELLABLE_STATUSES:
            raise BookingConflict(
                f"Booking {booking_id} is {booking.status} and cannot be rescheduled"
            )
        self._check_interval(start, end, now)
        facility = self._facilities.get_facility(booking.facility_id)
        self._check_available(facility, start, end)
        owner = CurrentUser(id=booking.user_id, role=self._repository.user_role(booking.user_id))
        self._policy_for(owner.role).validate(owner, facility, start, end)
        confirmed = not facility.requires_approval
        if confirmed:
            self._check_no_conflict(facility.id, start, end, exclude_id=booking.id)
        old_status = booking.status
        new_status = BookingStatus.CONFIRMED if confirmed else BookingStatus.PENDING
        self._repository.set_interval(booking, start, end)
        self._repository.set_status(booking, new_status)
        self._repository.add_history(booking.id, old_status, new_status, now, actor.id)
        self._commit_then_publish(booking, BookingConfirmed if confirmed else None, now)
        return booking

    def confirm_pending(self, booking_id: int, actor: CurrentUser) -> Booking:
        """Approve a PENDING booking after rechecking availability in the same transaction.

        Administrators only (UnauthorizedOperation otherwise).
        """
        self._require_admin(actor)
        booking = self._get_pending(booking_id)
        now = self._now()
        if booking.start_at < now:
            raise InvalidBookingTime(f"Booking {booking_id} has already started")
        facility = self._facilities.get_facility(booking.facility_id)
        self._check_available(facility, booking.start_at, booking.end_at)
        self._check_no_conflict(booking.facility_id, booking.start_at, booking.end_at)
        return self._change_status(booking, BookingStatus.CONFIRMED, actor, BookingConfirmed, now)

    def reject_pending(self, booking_id: int, actor: CurrentUser) -> Booking:
        """Reject a PENDING booking. Administrators only."""
        self._require_admin(actor)
        booking = self._get_pending(booking_id)
        return self._change_status(
            booking, BookingStatus.REJECTED, actor, BookingRejected, self._now()
        )

    def list_pending(self, actor: CurrentUser) -> list[Booking]:
        """Return the bookings waiting for an administrator's decision. Administrators only."""
        self._require_admin(actor)
        return self._repository.list_pending()

    def list_for_user(self, user_id: int) -> list[Booking]:
        """Return the user's own bookings (FR-09)."""
        return self._repository.list_for_user(user_id)

    def history(self, booking_id: int, actor: CurrentUser) -> list[BookingHistory]:
        """Return the booking's status changes; only its owner or an administrator may see them."""
        booking = self._get_visible(booking_id, actor)
        return self._repository.history_for(booking.id)

    def schedule(self, facility_id: int, day: date, actor: CurrentUser) -> list[ScheduleSlot]:
        """Return the facility's CONFIRMED bookings on that day as the actor may see them (FR-03).

        Other users' bookings are returned as times only, in line with the rule that another
        user's booking is never identified to a non-administrator.
        """
        bookings = self._repository.confirmed_on(facility_id, day)
        return [self._slot_for(booking, actor) for booking in bookings]

    @staticmethod
    def _slot_for(booking: Booking, actor: CurrentUser) -> ScheduleSlot:
        """Build the schedule entry, with the booking's identity only if the actor may know it."""
        if actor.role == Role.ADMIN or booking.user_id == actor.id:
            return ScheduleSlot(booking.start_at, booking.end_at, booking.id, booking.user_id)
        return ScheduleSlot(booking.start_at, booking.end_at)

    @staticmethod
    def _require_admin(actor: CurrentUser) -> None:
        """Raise UnauthorizedOperation unless the actor is an administrator.

        The approval routes check the role too; the service checks it again so the rule holds for
        every caller of the service, not only the HTTP API.
        """
        if actor.role != Role.ADMIN:
            raise UnauthorizedOperation("Only an administrator may decide or list pending bookings")

    def _get_visible(self, booking_id: int, actor: CurrentUser) -> Booking:
        """Return the booking if the actor owns it or is an administrator.

        Another user's booking gives the same NotFound as a missing one, so ids are not revealed.
        """
        booking = self._repository.get(booking_id)
        if booking is None or (actor.role != Role.ADMIN and booking.user_id != actor.id):
            raise self._not_found(booking_id)
        return booking

    @staticmethod
    def _not_found(booking_id: int) -> NotFound:
        """The one NotFound for a booking that is missing or hidden from the caller."""
        return NotFound(f"Booking {booking_id} not found")

    def _get_pending(self, booking_id: int) -> Booking:
        """Return the booking if it is PENDING; NotFound if missing, BookingConflict otherwise."""
        booking = self._repository.get(booking_id)
        if booking is None:
            raise self._not_found(booking_id)
        if booking.status != BookingStatus.PENDING:
            raise BookingConflict(f"Booking {booking_id} is {booking.status.value}, not PENDING")
        return booking

    def _change_status(
        self,
        booking: Booking,
        new_status: BookingStatus,
        actor: CurrentUser,
        event_type: type[BookingEvent],
        now: datetime,
    ) -> Booking:
        """Write the new status and its history row, commit, then publish the event.

        `now` is the one clock reading of this change: the history row and the event share it.
        """
        old_status = booking.status
        self._repository.set_status(booking, new_status)
        self._repository.add_history(booking.id, old_status, new_status, now, actor.id)
        self._commit_then_publish(booking, event_type, now)
        return booking

    def _commit_then_publish(
        self, booking: Booking, event_type: type[BookingEvent] | None, now: datetime
    ) -> None:
        """Commit the staged change, then publish its event (if it has one).

        The event is built before the commit, so publishing never touches the database again.
        """
        event = None if event_type is None else self._event(event_type, booking, now)
        self._repository.commit()
        if event is not None:
            self._publish(event)

    def _publish(self, event: BookingEvent) -> None:
        """Publish after the commit; a failing publisher is logged, never raised.

        EventPublisher.publish must not raise (app/core/interfaces.py). This guard holds the
        service to the same rule: the booking is committed, so reporting an error now would make
        the caller retry a change that already happened.
        """
        try:
            self._publisher.publish(event)
        except Exception:  # pylint: disable=broad-exception-caught  # no-raise rule after commit (see docstring)
            logger.exception(
                "Publishing %s for booking %s failed after the commit",
                type(event).__name__,
                event.booking_id,
            )

    @staticmethod
    def _event(event_type: type[BookingEvent], booking: Booking, now: datetime) -> BookingEvent:
        """Build an event about the booking from the values it holds now."""
        return event_type(
            booking_id=booking.id,
            user_id=booking.user_id,
            facility_id=booking.facility_id,
            occurred_at=now,
        )

    @staticmethod
    def _check_interval(start: datetime, end: datetime, now: datetime) -> None:
        """Raise InvalidBookingTime unless start < end and start is not in the past."""
        if end <= start:
            raise InvalidBookingTime("The booking must end after it starts")
        if start < now:
            raise InvalidBookingTime("The booking cannot start in the past")

    def _check_available(self, facility: FacilityInfo, start: datetime, end: datetime) -> None:
        """Raise FacilityUnavailable if the facility is inactive, closed or blocked then."""
        if not facility.active:
            raise FacilityUnavailable(f"Facility {facility.id} is not active")
        if not self._facilities.is_within_hours(facility.id, start, end):
            raise FacilityUnavailable(f"Facility {facility.id} is closed at that time")
        if self._facilities.overlaps_block(facility.id, start, end):
            raise FacilityUnavailable(f"Facility {facility.id} is blocked for maintenance")

    def _check_no_conflict(
        self, facility_id: int, start: datetime, end: datetime, exclude_id: int | None = None
    ) -> None:
        """Raise BookingConflict if [start, end) overlaps a CONFIRMED booking (FR-05)."""
        if self._repository.find_confirmed_overlaps(facility_id, start, end, exclude_id):
            raise BookingConflict("The facility is already booked for an overlapping time")
