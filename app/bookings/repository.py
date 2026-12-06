"""Database access for bookings and their history. All booking SQL lives here.

This is also the only booking code that knows SQLAlchemy's exceptions: a write that the database
cannot complete is rolled back, logged and re-raised as the domain error DataStoreUnavailable.
"""

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, datetime, time, timedelta

from sqlalchemy import Select, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.bookings.models import Booking, BookingHistory
from app.core.enums import BookingStatus, Role
from app.core.exceptions import DataStoreUnavailable
from app.users.models import User

logger = logging.getLogger(__name__)


class BookingRepository:
    """Stores and reads bookings through the session it is given.

    Writes are only staged (flushed); the service ends the transaction through `commit()`.

    Every engine runs `BEGIN IMMEDIATE` at the start of a transaction (app/core/db.py), so the
    overlap query and the insert that follows it run under SQLite's write lock.
    """

    def __init__(self, session: Session) -> None:
        self._session = session

    @contextmanager
    def _writing(self, action: str) -> Iterator[None]:
        """Run one flush or commit; on a database error roll back, log and raise a domain error.

        Typical cause: another connection holds SQLite's lock for longer than `busy_timeout`.
        The rollback leaves the session clean, so nothing half-written survives the request.
        """
        try:
            yield
        except SQLAlchemyError as exc:
            self._session.rollback()
            logger.exception("Booking store could not %s; the transaction was rolled back", action)
            raise DataStoreUnavailable(
                "The booking could not be saved because the database is busy; try again"
            ) from exc

    def add(
        self,
        user_id: int,
        facility_id: int,
        start: datetime,
        end: datetime,
        status: BookingStatus,
    ) -> Booking:
        """Stage a new booking and return it with its id."""
        booking = Booking(
            user_id=user_id, facility_id=facility_id, start_at=start, end_at=end, status=status
        )
        self._session.add(booking)
        with self._writing("add a booking"):
            self._session.flush()
        return booking

    def get(self, booking_id: int) -> Booking | None:
        """Return the booking or None."""
        return self._session.get(Booking, booking_id)

    @staticmethod
    def _confirmed_overlapping(
        facility_id: int, start: datetime, end: datetime
    ) -> Select[tuple[Booking]]:
        """The one overlap rule: the facility's CONFIRMED bookings that intersect [start, end).

        Half-open intervals, so a booking that only touches start or end is not included.
        """
        return select(Booking).where(
            Booking.facility_id == facility_id,
            Booking.status == BookingStatus.CONFIRMED,
            Booking.start_at < end,
            start < Booking.end_at,
        )

    def set_interval(self, booking: Booking, start: datetime, end: datetime) -> None:
        """Stage the booking's new [start, end) (reschedule, FR-07)."""
        booking.start_at, booking.end_at = start, end
        with self._writing("move a booking"):
            self._session.flush()

    def user_role(self, user_id: int) -> Role:
        """Return the role stored for the user (a booking's owner always exists: foreign key)."""
        return self._session.scalars(select(User.role).where(User.id == user_id)).one()

    def set_status(self, booking: Booking, status: BookingStatus) -> None:
        """Stage the booking's new status (written with the transaction's other changes)."""
        booking.status = status
        with self._writing("change a booking's status"):
            self._session.flush()

    def find_confirmed_overlaps(
        self, facility_id: int, start: datetime, end: datetime, exclude_id: int | None = None
    ) -> list[Booking]:
        """Return CONFIRMED bookings of the facility that overlap [start, end) (half-open)."""
        query = self._confirmed_overlapping(facility_id, start, end)
        if exclude_id is not None:
            query = query.where(Booking.id != exclude_id)
        return list(self._session.scalars(query))

    def add_history(
        self,
        booking_id: int,
        old_status: BookingStatus | None,
        new_status: BookingStatus,
        changed_at: datetime,
        actor_id: int,
    ) -> None:
        """Stage one status-change row (FR-09)."""
        self._session.add(
            BookingHistory(
                booking_id=booking_id,
                old_status=old_status,
                new_status=new_status,
                changed_at=changed_at,
                actor_id=actor_id,
            )
        )
        with self._writing("add a history row"):
            self._session.flush()

    def history_for(self, booking_id: int) -> list[BookingHistory]:
        """Return the booking's status changes, oldest first."""
        query = (
            select(BookingHistory)
            .where(BookingHistory.booking_id == booking_id)
            .order_by(BookingHistory.changed_at, BookingHistory.id)
        )
        return list(self._session.scalars(query))

    def list_for_user(self, user_id: int) -> list[Booking]:
        """Return the user's bookings ordered by start time."""
        query = select(Booking).where(Booking.user_id == user_id).order_by(Booking.start_at)
        return list(self._session.scalars(query))

    def list_pending(self) -> list[Booking]:
        """Return the PENDING bookings ordered by start time."""
        query = (
            select(Booking)
            .where(Booking.status == BookingStatus.PENDING)
            .order_by(Booking.start_at, Booking.id)
        )
        return list(self._session.scalars(query))

    def confirmed_on(self, facility_id: int, day: date) -> list[Booking]:
        """Return the facility's CONFIRMED bookings that overlap `day`, ordered by start time."""
        day_start = datetime.combine(day, time.min)
        day_end = day_start + timedelta(days=1)
        query = self._confirmed_overlapping(facility_id, day_start, day_end)
        return list(self._session.scalars(query.order_by(Booking.start_at)))

    def commit(self) -> None:
        """Commit the current transaction."""
        with self._writing("commit"):
            self._session.commit()
