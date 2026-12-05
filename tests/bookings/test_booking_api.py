"""API tests for bookings (FR-03, FR-04, FR-05, FR-07, FR-09).

get_booking_service is overridden with a service on the test session that uses the real
repository and SqlFacilityLookup, an allow-all policy (role policies are tested in the approvals
module) and a fixed clock: Monday 23 Nov 2026 08:00 UTC.
"""

from collections.abc import Callable, Iterator
from datetime import datetime, time

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, event, select
from sqlalchemy.orm import Session

from app.approvals.policies import policy_for
from app.bookings.models import Booking
from app.bookings.repository import BookingRepository
from app.bookings.router import get_booking_service
from app.bookings.service import BookingService
from app.core.deps import CurrentUser, get_current_user
from app.core.enums import Role
from app.facilities.lookup import SqlFacilityLookup
from app.facilities.models import Facility, FacilityOperatingHours
from app.main import app
from app.users.models import User
from tests.bookings.fakes import FakePolicy, FakePublisher

NOW = datetime(2026, 11, 23, 8, 0)
STUDENT_ID, OTHER_ID, ADMIN_ID = 1, 2, 3


@pytest.fixture
def world(db_session: Session) -> dict[str, Facility]:
    """Three users, a lab and a restricted hall, both open Monday 08:00-20:00."""
    db_session.add_all(
        [
            User(id=STUDENT_ID, name="S", email="s@example.com", role=Role.STUDENT,
                 password_hash="x"),
            User(id=OTHER_ID, name="O", email="o@example.com", role=Role.STUDENT,
                 password_hash="x"),
            User(id=ADMIN_ID, name="A", email="a@example.com", role=Role.ADMIN, password_hash="x"),
        ]
    )
    lab = Facility(name="Lab", capacity=30, requires_approval=False, active=True)
    hall = Facility(name="Hall", capacity=300, requires_approval=True, active=True)
    db_session.add_all([lab, hall])
    db_session.flush()
    db_session.add_all(
        [
            FacilityOperatingHours(
                facility_id=f.id, weekday=0, opens_at=time(8, 0), closes_at=time(20, 0)
            )
            for f in (lab, hall)
        ]
    )
    db_session.commit()
    return {"lab": lab, "hall": hall}


@pytest.fixture
def api(client: TestClient, db_session: Session) -> Iterator[TestClient]:
    """The client, with the booking service built on the test session."""

    def _service() -> BookingService:
        return BookingService(
            repository=BookingRepository(db_session),
            facilities=SqlFacilityLookup(db_session),
            policy_for=lambda _role: FakePolicy(),
            publisher=FakePublisher([]),
            now=lambda: NOW,
        )

    app.dependency_overrides[get_booking_service] = _service
    yield client


def _book(api: TestClient, facility: Facility, start: str, end: str):  # type: ignore[no-untyped-def]
    return api.post(
        "/bookings", json={"facility_id": facility.id, "start_at": start, "end_at": end}
    )


# ---- POST /bookings ----


def test_student_books_a_free_slot(
    api: TestClient, as_user: Callable[..., CurrentUser], world: dict[str, Facility]
) -> None:
    as_user(Role.STUDENT, STUDENT_ID)

    response = _book(api, world["lab"], "2026-11-23T10:00:00", "2026-11-23T11:00:00")

    assert response.status_code == 201
    body = response.json()
    assert isinstance(body["id"], int)
    assert body["status"] == "CONFIRMED"
    assert body["user_id"] == STUDENT_ID
    assert body["facility_id"] == world["lab"].id
    assert body["start_at"] == "2026-11-23T10:00:00"
    assert body["end_at"] == "2026-11-23T11:00:00"


def test_restricted_facility_gives_pending(
    api: TestClient, as_user: Callable[..., CurrentUser], world: dict[str, Facility]
) -> None:
    as_user(Role.STUDENT, STUDENT_ID)

    response = _book(api, world["hall"], "2026-11-23T10:00:00", "2026-11-23T11:00:00")

    assert response.status_code == 201
    assert response.json()["status"] == "PENDING"


def test_overlapping_request_returns_409(
    api: TestClient, as_user: Callable[..., CurrentUser], world: dict[str, Facility]
) -> None:
    as_user(Role.STUDENT, STUDENT_ID)
    _book(api, world["lab"], "2026-11-23T10:00:00", "2026-11-23T12:00:00")
    as_user(Role.STUDENT, OTHER_ID)

    response = _book(api, world["lab"], "2026-11-23T11:00:00", "2026-11-23T13:00:00")

    assert response.status_code == 409
    assert response.json()["error"] == "BookingConflict"


def test_outside_hours_returns_409(
    api: TestClient, as_user: Callable[..., CurrentUser], world: dict[str, Facility]
) -> None:
    as_user(Role.STUDENT, STUDENT_ID)

    response = _book(api, world["lab"], "2026-11-23T19:30:00", "2026-11-23T20:30:00")

    assert response.status_code == 409
    assert response.json()["error"] == "FacilityUnavailable"


def test_end_before_start_returns_422(
    api: TestClient, as_user: Callable[..., CurrentUser], world: dict[str, Facility]
) -> None:
    as_user(Role.STUDENT, STUDENT_ID)

    response = _book(api, world["lab"], "2026-11-23T11:00:00", "2026-11-23T10:00:00")

    assert response.status_code == 422


def test_timezone_aware_input_is_stored_as_naive_utc(
    api: TestClient,
    as_user: Callable[..., CurrentUser],
    world: dict[str, Facility],
    db_session: Session,
) -> None:
    as_user(Role.STUDENT, STUDENT_ID)

    response = _book(api, world["lab"], "2026-11-23T15:00:00+05:00", "2026-11-23T16:00:00+05:00")

    assert response.status_code == 201
    stored = db_session.get(Booking, response.json()["id"])
    assert stored is not None
    assert (stored.start_at, stored.end_at) == (
        datetime(2026, 11, 23, 10, 0),
        datetime(2026, 11, 23, 11, 0),
    )


@pytest.mark.usefixtures("world")
def test_booking_without_authentication_returns_401(api: TestClient) -> None:
    response = api.post(
        "/bookings",
        json={"facility_id": 1, "start_at": "2026-11-23T10:00:00", "end_at": "2026-11-23T11:00:00"},
    )

    assert response.status_code == 401


# ---- GET /bookings/me ----


def test_me_lists_only_my_bookings(
    api: TestClient, as_user: Callable[..., CurrentUser], world: dict[str, Facility]
) -> None:
    as_user(Role.STUDENT, STUDENT_ID)
    mine = _book(api, world["lab"], "2026-11-23T10:00:00", "2026-11-23T11:00:00").json()
    as_user(Role.STUDENT, OTHER_ID)
    _book(api, world["lab"], "2026-11-23T12:00:00", "2026-11-23T13:00:00")
    as_user(Role.STUDENT, STUDENT_ID)

    response = api.get("/bookings/me")

    assert response.status_code == 200
    assert [b["id"] for b in response.json()] == [mine["id"]]


# ---- POST /bookings/{id}/cancel and GET /bookings/{id}/history ----


def test_cancel_then_history_shows_both_changes(
    api: TestClient, as_user: Callable[..., CurrentUser], world: dict[str, Facility]
) -> None:
    as_user(Role.STUDENT, STUDENT_ID)
    booking = _book(api, world["lab"], "2026-11-23T10:00:00", "2026-11-23T11:00:00").json()

    cancelled = api.post(f"/bookings/{booking['id']}/cancel")
    history = api.get(f"/bookings/{booking['id']}/history")

    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "CANCELLED"
    assert history.status_code == 200
    assert [(h["old_status"], h["new_status"], h["actor_id"]) for h in history.json()] == [
        (None, "CONFIRMED", STUDENT_ID),
        ("CONFIRMED", "CANCELLED", STUDENT_ID),
    ]


def test_cancelling_twice_returns_409(
    api: TestClient, as_user: Callable[..., CurrentUser], world: dict[str, Facility]
) -> None:
    as_user(Role.STUDENT, STUDENT_ID)
    booking = _book(api, world["lab"], "2026-11-23T10:00:00", "2026-11-23T11:00:00").json()
    api.post(f"/bookings/{booking['id']}/cancel")

    response = api.post(f"/bookings/{booking['id']}/cancel")

    assert response.status_code == 409


def test_another_student_cannot_cancel_or_see_history(
    api: TestClient,
    as_user: Callable[..., CurrentUser],
    world: dict[str, Facility],
    db_session: Session,
) -> None:
    as_user(Role.STUDENT, STUDENT_ID)
    booking = _book(api, world["lab"], "2026-11-23T10:00:00", "2026-11-23T11:00:00").json()
    as_user(Role.STUDENT, OTHER_ID)

    cancel = api.post(f"/bookings/{booking['id']}/cancel")
    history = api.get(f"/bookings/{booking['id']}/history")

    assert (cancel.status_code, history.status_code) == (404, 404)
    stored = db_session.scalar(select(Booking).where(Booking.id == booking["id"]))
    assert stored is not None
    assert stored.status == "CONFIRMED"


def test_admin_sees_any_bookings_history(
    api: TestClient, as_user: Callable[..., CurrentUser], world: dict[str, Facility]
) -> None:
    as_user(Role.STUDENT, STUDENT_ID)
    booking = _book(api, world["lab"], "2026-11-23T10:00:00", "2026-11-23T11:00:00").json()
    as_user(Role.ADMIN, ADMIN_ID)

    response = api.get(f"/bookings/{booking['id']}/history")

    assert response.status_code == 200
    assert len(response.json()) == 1


# ---- GET /bookings/schedule ----


def test_schedule_lists_that_days_confirmed_bookings_only(
    api: TestClient, as_user: Callable[..., CurrentUser], world: dict[str, Facility]
) -> None:
    as_user(Role.STUDENT, STUDENT_ID)
    kept = _book(api, world["lab"], "2026-11-23T10:00:00", "2026-11-23T11:00:00").json()
    gone = _book(api, world["lab"], "2026-11-23T12:00:00", "2026-11-23T13:00:00").json()
    api.post(f"/bookings/{gone['id']}/cancel")
    _book(api, world["lab"], "2026-11-30T10:00:00", "2026-11-30T11:00:00")

    response = api.get(f"/bookings/schedule?facility_id={world['lab'].id}&date=2026-11-23")

    assert response.status_code == 200
    assert [b["id"] for b in response.json()] == [kept["id"]]


# ======== M3: inspection Major defects (INS-05, INS-02) ========

# ---- INS-05: the schedule hides who made other users' bookings ----


def _two_students_book_the_lab(
    api: TestClient, as_user: Callable[..., CurrentUser], lab: Facility
) -> tuple[int, int]:
    as_user(Role.STUDENT, STUDENT_ID)
    mine = _book(api, lab, "2026-11-23T10:00:00", "2026-11-23T11:00:00").json()
    as_user(Role.STUDENT, OTHER_ID)
    theirs = _book(api, lab, "2026-11-23T12:00:00", "2026-11-23T13:00:00").json()
    return mine["id"], theirs["id"]


def test_schedule_hides_id_and_user_of_another_students_booking(
    api: TestClient, as_user: Callable[..., CurrentUser], world: dict[str, Facility]
) -> None:
    mine_id, _theirs_id = _two_students_book_the_lab(api, as_user, world["lab"])
    as_user(Role.STUDENT, STUDENT_ID)

    response = api.get(f"/bookings/schedule?facility_id={world['lab'].id}&date=2026-11-23")

    assert response.status_code == 200
    mine, theirs = response.json()
    assert (mine["id"], mine["user_id"]) == (mine_id, STUDENT_ID)
    assert (mine["start_at"], mine["end_at"]) == ("2026-11-23T10:00:00", "2026-11-23T11:00:00")
    assert theirs.get("id") is None
    assert theirs.get("user_id") is None
    assert (theirs["start_at"], theirs["end_at"]) == ("2026-11-23T12:00:00", "2026-11-23T13:00:00")


def test_schedule_shows_an_admin_every_id_and_user(
    api: TestClient, as_user: Callable[..., CurrentUser], world: dict[str, Facility]
) -> None:
    mine_id, theirs_id = _two_students_book_the_lab(api, as_user, world["lab"])
    as_user(Role.ADMIN, ADMIN_ID)

    response = api.get(f"/bookings/schedule?facility_id={world['lab'].id}&date=2026-11-23")

    assert response.status_code == 200
    assert [(b["id"], b["user_id"]) for b in response.json()] == [
        (mine_id, STUDENT_ID),
        (theirs_id, OTHER_ID),
    ]


# ---- INS-02: no SQL after the COMMIT of a booking change ----


@pytest.fixture
def sql_trace(engine: Engine) -> Iterator[list[str]]:
    """Every statement the test engine runs, in order, with "COMMIT" for each commit."""
    trace: list[str] = []

    def _statement(_conn, _cursor, statement, *_rest):  # type: ignore[no-untyped-def]
        trace.append(statement)

    def _commit(_conn):  # type: ignore[no-untyped-def]
        trace.append("COMMIT")

    event.listen(engine, "before_cursor_execute", _statement)
    event.listen(engine, "commit", _commit)
    yield trace
    event.remove(engine, "before_cursor_execute", _statement)
    event.remove(engine, "commit", _commit)


def test_requesting_a_booking_runs_no_sql_after_the_commit(
    api: TestClient,
    as_user: Callable[..., CurrentUser],
    world: dict[str, Facility],
    sql_trace: list[str],
) -> None:
    as_user(Role.STUDENT, STUDENT_ID)
    sql_trace.clear()

    response = _book(api, world["lab"], "2026-11-23T10:00:00", "2026-11-23T11:00:00")

    assert response.status_code == 201
    assert any(statement.startswith("INSERT INTO bookings") for statement in sql_trace)
    assert sql_trace[sql_trace.index("COMMIT") + 1 :] == []


def test_approving_a_booking_runs_no_sql_after_the_commit(
    api: TestClient,
    as_user: Callable[..., CurrentUser],
    world: dict[str, Facility],
    sql_trace: list[str],
) -> None:
    as_user(Role.STUDENT, STUDENT_ID)
    pending = _book(api, world["hall"], "2026-11-23T10:00:00", "2026-11-23T11:00:00").json()
    as_user(Role.ADMIN, ADMIN_ID)
    sql_trace.clear()

    response = api.post(f"/approvals/{pending['id']}/approve")

    assert response.status_code == 200
    assert response.json()["status"] == "CONFIRMED"
    assert any(statement.startswith("UPDATE bookings") for statement in sql_trace)
    assert sql_trace[sql_trace.index("COMMIT") + 1 :] == []


# ---- black-box TC-04-03: the shortest booking ----


def test_one_minute_booking_is_accepted(
    api: TestClient, as_user: Callable[..., CurrentUser], world: dict[str, Facility]
) -> None:
    as_user(Role.STUDENT, STUDENT_ID)

    response = _book(api, world["lab"], "2026-11-23T10:00:00", "2026-11-23T10:01:00")

    assert response.status_code == 201
    assert response.json()["status"] == "CONFIRMED"


# ======== FR-07: POST /bookings/{id}/reschedule ========


def _reschedule(api: TestClient, booking_id: int, start: str, end: str):  # type: ignore[no-untyped-def]
    return api.post(
        f"/bookings/{booking_id}/reschedule", json={"start_at": start, "end_at": end}
    )


def test_owner_reschedules_to_a_free_slot(
    api: TestClient, as_user: Callable[..., CurrentUser], world: dict[str, Facility]
) -> None:
    as_user(Role.STUDENT, STUDENT_ID)
    booking = _book(api, world["lab"], "2026-11-23T10:00:00", "2026-11-23T11:00:00").json()

    response = _reschedule(api, booking["id"], "2026-11-23T14:00:00", "2026-11-23T15:00:00")
    history = api.get(f"/bookings/{booking['id']}/history")

    assert response.status_code == 200
    body = response.json()
    assert (body["id"], body["status"]) == (booking["id"], "CONFIRMED")
    assert (body["start_at"], body["end_at"]) == ("2026-11-23T14:00:00", "2026-11-23T15:00:00")
    assert [(h["old_status"], h["new_status"]) for h in history.json()] == [
        (None, "CONFIRMED"),
        ("CONFIRMED", "CONFIRMED"),
    ]


def test_reschedule_onto_a_slot_overlapping_only_itself_returns_200(
    api: TestClient, as_user: Callable[..., CurrentUser], world: dict[str, Facility]
) -> None:
    as_user(Role.STUDENT, STUDENT_ID)
    booking = _book(api, world["lab"], "2026-11-23T10:00:00", "2026-11-23T12:00:00").json()

    response = _reschedule(api, booking["id"], "2026-11-23T11:00:00", "2026-11-23T13:00:00")

    assert response.status_code == 200


def test_reschedule_onto_another_confirmed_booking_returns_409(
    api: TestClient, as_user: Callable[..., CurrentUser], world: dict[str, Facility]
) -> None:
    as_user(Role.STUDENT, OTHER_ID)
    _book(api, world["lab"], "2026-11-23T14:00:00", "2026-11-23T15:00:00")
    as_user(Role.STUDENT, STUDENT_ID)
    booking = _book(api, world["lab"], "2026-11-23T10:00:00", "2026-11-23T11:00:00").json()

    response = _reschedule(api, booking["id"], "2026-11-23T14:30:00", "2026-11-23T15:30:00")

    assert response.status_code == 409
    assert response.json()["error"] == "BookingConflict"


def test_reschedule_of_another_users_booking_returns_404(
    api: TestClient, as_user: Callable[..., CurrentUser], world: dict[str, Facility]
) -> None:
    as_user(Role.STUDENT, STUDENT_ID)
    booking = _book(api, world["lab"], "2026-11-23T10:00:00", "2026-11-23T11:00:00").json()
    as_user(Role.STUDENT, OTHER_ID)

    response = _reschedule(api, booking["id"], "2026-11-23T14:00:00", "2026-11-23T15:00:00")

    assert response.status_code == 404


def test_reschedule_of_a_cancelled_booking_returns_409(
    api: TestClient, as_user: Callable[..., CurrentUser], world: dict[str, Facility]
) -> None:
    as_user(Role.STUDENT, STUDENT_ID)
    booking = _book(api, world["lab"], "2026-11-23T10:00:00", "2026-11-23T11:00:00").json()
    api.post(f"/bookings/{booking['id']}/cancel")

    response = _reschedule(api, booking["id"], "2026-11-23T14:00:00", "2026-11-23T15:00:00")

    assert response.status_code == 409


def test_reschedule_on_a_restricted_facility_returns_pending(
    api: TestClient, as_user: Callable[..., CurrentUser], world: dict[str, Facility]
) -> None:
    as_user(Role.STUDENT, STUDENT_ID)
    booking = _book(api, world["hall"], "2026-11-23T10:00:00", "2026-11-23T11:00:00").json()
    as_user(Role.ADMIN, ADMIN_ID)
    api.post(f"/approvals/{booking['id']}/approve")
    as_user(Role.STUDENT, STUDENT_ID)

    response = _reschedule(api, booking["id"], "2026-11-23T14:00:00", "2026-11-23T15:00:00")

    assert response.status_code == 200
    assert response.json()["status"] == "PENDING"


def test_reschedule_without_authentication_returns_401(
    api: TestClient, as_user: Callable[..., CurrentUser], world: dict[str, Facility]
) -> None:
    as_user(Role.STUDENT, STUDENT_ID)
    booking = _book(api, world["lab"], "2026-11-23T10:00:00", "2026-11-23T11:00:00").json()
    app.dependency_overrides.pop(get_current_user)

    response = _reschedule(api, booking["id"], "2026-11-23T14:00:00", "2026-11-23T15:00:00")

    assert response.status_code == 401


@pytest.fixture
def api_with_policies(client: TestClient, db_session: Session) -> Iterator[TestClient]:
    """Like `api`, but with the real role policies (FR-06)."""

    def _service() -> BookingService:
        return BookingService(
            repository=BookingRepository(db_session),
            facilities=SqlFacilityLookup(db_session),
            policy_for=policy_for,
            publisher=FakePublisher([]),
            now=lambda: NOW,
        )

    app.dependency_overrides[get_booking_service] = _service
    yield client


def test_student_reschedule_longer_than_two_hours_returns_422(
    api_with_policies: TestClient,
    as_user: Callable[..., CurrentUser],
    world: dict[str, Facility],
) -> None:
    as_user(Role.STUDENT, STUDENT_ID)
    booking = _book(
        api_with_policies, world["lab"], "2026-11-23T10:00:00", "2026-11-23T11:00:00"
    ).json()

    response = _reschedule(
        api_with_policies, booking["id"], "2026-11-23T14:00:00", "2026-11-23T16:30:00"
    )

    assert response.status_code == 422
    assert response.json()["error"] == "PolicyViolation"


def test_admin_reschedule_of_a_students_booking_applies_the_students_limit(
    api_with_policies: TestClient,
    as_user: Callable[..., CurrentUser],
    world: dict[str, Facility],
) -> None:
    as_user(Role.STUDENT, STUDENT_ID)
    booking = _book(
        api_with_policies, world["lab"], "2026-11-23T10:00:00", "2026-11-23T11:00:00"
    ).json()
    as_user(Role.ADMIN, ADMIN_ID)

    response = _reschedule(
        api_with_policies, booking["id"], "2026-11-23T14:00:00", "2026-11-23T16:30:00"
    )

    assert response.status_code == 422
