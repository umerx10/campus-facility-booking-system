"""QR-02 / VAL-10: timed availability workload with 20 simulated users.

Target (M1, QR-02): with 20 simulated users, at least 95% of availability requests finish within
2 seconds. Workload: 20 threads, released together by a Barrier, each make 10 availability
requests through the real application and a file database: 5 x GET /facilities/{id}/schedule
(hours and maintenance blocks) and 5 x GET /bookings/schedule (taken slots), on a day with 20
confirmed bookings and 2 blocks. Every request opens its own session, so the requests compete for
SQLite exactly as concurrent API clients do. Latency is measured per request with perf_counter.
Run with `-s` to print the figures used in docs/m3/test-execution-report.md.
"""

import statistics
import threading
import time
from collections.abc import Iterator
from datetime import date, datetime, timedelta
from datetime import time as clock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.bookings.models import Booking
from app.core.db import get_session
from app.core.deps import CurrentUser, get_current_user
from app.core.enums import BookingStatus, Role
from app.facilities.models import Facility, FacilityBlock, FacilityOperatingHours
from app.main import app
from app.users.models import User

USERS = 20
REQUESTS_PER_USER = 10
TARGET_P95_SECONDS = 2.0
DAY = date(2027, 1, 4)  # a Monday


@pytest.fixture
def loaded_app(session_factory_file: sessionmaker[Session]) -> Iterator[int]:
    """A facility open all week with 20 confirmed bookings and 2 blocks on DAY; returns its id."""
    with session_factory_file() as session:
        session.add(User(id=1, name="Load", email="load@example.com", role=Role.STUDENT,
                         password_hash="x"))
        facility = Facility(name="Main Hall", capacity=300, requires_approval=False, active=True)
        session.add(facility)
        session.flush()
        session.add_all(
            FacilityOperatingHours(facility_id=facility.id, weekday=d, opens_at=clock(0, 0),
                                   closes_at=clock(23, 59))
            for d in range(7)
        )
        start = datetime.combine(DAY, clock(0, 0))
        session.add_all(
            Booking(user_id=1, facility_id=facility.id, start_at=start + timedelta(hours=h),
                    end_at=start + timedelta(hours=h, minutes=50),
                    status=BookingStatus.CONFIRMED)
            for h in range(20)
        )
        session.add_all(
            FacilityBlock(facility_id=facility.id, start_at=start + timedelta(hours=h, minutes=50),
                          end_at=start + timedelta(hours=h, minutes=55), reason="Cleaning")
            for h in (8, 16)
        )
        session.commit()
        facility_id = facility.id

    def _session() -> Iterator[Session]:
        with session_factory_file() as request_session:
            yield request_session

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_current_user] = lambda: CurrentUser(1, Role.STUDENT)
    yield facility_id
    app.dependency_overrides.clear()


def _user(facility_id: int, barrier: threading.Barrier, results: list[tuple[int, float]]) -> None:
    client = TestClient(app)
    paths = [
        f"/facilities/{facility_id}/schedule?date={DAY.isoformat()}",
        f"/bookings/schedule?facility_id={facility_id}&date={DAY.isoformat()}",
    ]
    barrier.wait()
    for i in range(REQUESTS_PER_USER):
        began = time.perf_counter()
        response = client.get(paths[i % 2])
        results.append((response.status_code, time.perf_counter() - began))


def test_availability_p95_is_within_two_seconds_for_20_users(loaded_app: int) -> None:
    barrier = threading.Barrier(USERS)
    results: list[tuple[int, float]] = []
    threads = [
        threading.Thread(target=_user, args=(loaded_app, barrier, results)) for _ in range(USERS)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=120)

    latencies = sorted(seconds for _, seconds in results)
    p95 = statistics.quantiles(latencies, n=100, method="inclusive")[94]
    print(
        f"\nQR-02 workload: {len(latencies)} requests, {USERS} users; "
        f"p50 {statistics.median(latencies) * 1000:.1f} ms, p95 {p95 * 1000:.1f} ms, "
        f"max {latencies[-1] * 1000:.1f} ms; "
        f"within 2 s: {sum(s <= TARGET_P95_SECONDS for s in latencies)}/{len(latencies)}"
    )
    assert len(results) == USERS * REQUESTS_PER_USER
    assert all(status == 200 for status, _ in results)
    assert p95 <= TARGET_P95_SECONDS
