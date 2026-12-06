"""Real-database integration tests for FR-08 approval workflows (M3 U2)."""

from collections.abc import Callable, Iterator
from datetime import datetime, time
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.approvals.policies import policy_for
from app.bookings.models import Booking, BookingHistory
from app.bookings.publisher import BookingEventPublisher
from app.bookings.repository import BookingRepository
from app.bookings.router import get_booking_service
from app.bookings.service import BookingService
from app.core.deps import CurrentUser
from app.core.enums import BookingStatus, Role
from app.facilities.lookup import SqlFacilityLookup
from app.facilities.models import Facility, FacilityOperatingHours
from app.main import app
from app.notifications.factory import NotificationFactory
from app.notifications.models import Notification
from app.notifications.subscriber import NotificationSubscriber
from app.users.models import User

NOW = datetime(2026, 11, 23, 8, 0)
STUDENT_ID = 1
ADMIN_ID = 2


class ImmediateExecutor:  # pylint: disable=too-few-public-methods
    """Run notifications synchronously; single-method executor by design."""

    def submit(self, fn: Callable[..., Any], /, *args: Any, **kwargs: Any) -> None:
        """Execute the real subscriber without scheduling another thread."""
        fn(*args, **kwargs)


@pytest.fixture
def approval_world(
    client: TestClient, db_session: Session, engine: Any
) -> Iterator[tuple[TestClient, Facility, list[datetime]]]:
    """Wire actual booking/repository/notification components to isolated SQLite."""
    db_session.add_all(
        [
            User(
                id=STUDENT_ID,
                name="Student",
                email="approval-student@example.com",
                role=Role.STUDENT,
                password_hash="x",
            ),
            User(
                id=ADMIN_ID,
                name="Admin",
                email="approval-admin@example.com",
                role=Role.ADMIN,
                password_hash="x",
            ),
        ]
    )
    hall = Facility(name="Approval Hall", capacity=50, requires_approval=True, active=True)
    db_session.add(hall)
    db_session.flush()
    db_session.add(
        FacilityOperatingHours(
            facility_id=hall.id,
            weekday=0,
            opens_at=time(8, 0),
            closes_at=time(20, 0),
        )
    )
    db_session.commit()

    clock = [NOW]
    publisher = BookingEventPublisher()

    def new_session() -> Session:
        """Give the notification subscriber an independent real SQLAlchemy Session."""
        return Session(engine, expire_on_commit=False)

    NotificationSubscriber(
        NotificationFactory(), new_session, ImmediateExecutor()
    ).register(publisher)

    def real_service() -> BookingService:
        return BookingService(
            repository=BookingRepository(db_session),
            facilities=SqlFacilityLookup(db_session),
            policy_for=policy_for,
            publisher=publisher,
            now=lambda: clock[0],
        )

    app.dependency_overrides[get_booking_service] = real_service
    yield client, hall, clock


def request_pending(api: TestClient, facility_id: int) -> int:
    """Create a pending restricted-facility request through the real HTTP API."""
    result = api.post(
        "/bookings",
        json={
            "facility_id": facility_id,
            "start_at": "2026-11-23T10:00:00",
            "end_at": "2026-11-23T11:00:00",
        },
    )
    assert result.status_code == 201, result.text
    assert result.json()["status"] == "PENDING"
    return result.json()["id"]


def test_approve_persists_status_history_and_notification(
    approval_world: tuple[TestClient, Facility, list[datetime]],
    as_user: Callable[..., CurrentUser],
    db_session: Session,
) -> None:
    """Approval commits CONFIRMED, creates history, and stores a real notice."""
    api, hall, _clock = approval_world
    as_user(Role.STUDENT, STUDENT_ID)
    booking_id = request_pending(api, hall.id)

    as_user(Role.ADMIN, ADMIN_ID)
    response = api.post(f"/approvals/{booking_id}/approve")
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "CONFIRMED"

    stored = db_session.get(Booking, booking_id)
    assert stored is not None
    assert stored.status == BookingStatus.CONFIRMED

    history = db_session.scalars(
        select(BookingHistory)
        .where(BookingHistory.booking_id == booking_id)
        .order_by(BookingHistory.id)
    ).all()
    assert [(row.old_status, row.new_status, row.actor_id) for row in history] == [
        (None, BookingStatus.PENDING, STUDENT_ID),
        (BookingStatus.PENDING, BookingStatus.CONFIRMED, ADMIN_ID),
    ]

    notifications = db_session.scalars(select(Notification)).all()
    assert len(notifications) == 1
    assert notifications[0].user_id == STUDENT_ID
    assert notifications[0].event_type == "BOOKING_CONFIRMED"
    assert f"#{booking_id}" in notifications[0].message


def test_approve_past_slot_returns_422_and_keeps_pending(
    approval_world: tuple[TestClient, Facility, list[datetime]],
    as_user: Callable[..., CurrentUser],
    db_session: Session,
) -> None:
    """An admin cannot approve a request whose start time has passed."""
    api, hall, clock = approval_world
    as_user(Role.STUDENT, STUDENT_ID)
    booking_id = request_pending(api, hall.id)
    clock[0] = datetime(2026, 11, 23, 10, 30)

    as_user(Role.ADMIN, ADMIN_ID)
    response = api.post(f"/approvals/{booking_id}/approve")
    assert response.status_code == 422, response.text
    assert db_session.get(Booking, booking_id).status == BookingStatus.PENDING
    assert db_session.scalar(
        select(Notification.id).where(Notification.event_type == "BOOKING_CONFIRMED")
    ) is None


def test_approve_conflicting_confirmed_slot_returns_409(
    approval_world: tuple[TestClient, Facility, list[datetime]],
    as_user: Callable[..., CurrentUser],
    db_session: Session,
) -> None:
    """Approval rechecks real confirmed overlaps rather than blindly committing."""
    api, hall, _clock = approval_world
    as_user(Role.STUDENT, STUDENT_ID)
    booking_id = request_pending(api, hall.id)

    # A confirmed booking may already exist when the pending request is reviewed.
    db_session.add(
        Booking(
            user_id=ADMIN_ID,
            facility_id=hall.id,
            start_at=datetime(2026, 11, 23, 10, 30),
            end_at=datetime(2026, 11, 23, 11, 30),
            status=BookingStatus.CONFIRMED,
        )
    )
    db_session.commit()

    as_user(Role.ADMIN, ADMIN_ID)
    response = api.post(f"/approvals/{booking_id}/approve")
    assert response.status_code == 409, response.text
    assert db_session.get(Booking, booking_id).status == BookingStatus.PENDING


def test_student_cannot_approve_pending_booking(
    approval_world: tuple[TestClient, Facility, list[datetime]],
    as_user: Callable[..., CurrentUser],
    db_session: Session,
) -> None:
    """A student receives HTTP 403 and cannot change the stored booking."""
    api, hall, _clock = approval_world
    as_user(Role.STUDENT, STUDENT_ID)
    booking_id = request_pending(api, hall.id)

    response = api.post(f"/approvals/{booking_id}/approve")
    assert response.status_code == 403, response.text
    assert db_session.get(Booking, booking_id).status == BookingStatus.PENDING
