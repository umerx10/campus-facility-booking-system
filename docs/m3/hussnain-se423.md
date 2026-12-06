# SE423 M3: Hussnain Abbas, Booking and Scheduling

Module: `app/bookings/` (FR-03 booking half, FR-04, FR-05, FR-07, FR-09). Every claim below names
the commit or file it rests on. Numbers were produced locally with Python 3.11.7 on the commit
named, and in CI (GitHub Actions, Python 3.12).

Two builds are named: the *booking build* `0b6f7bf` (head of my last code branch before the merge,
**285 tests**) and the *integrated build* `ec7f303` (`develop` on 5 Dec with every member's merged
work, **291 tests**: the 285 plus Danish's 2 failure-injection tests and Umer's 4 approval-flow
tests).

## 1. What I built or fixed in M3

| Work | Ids | Tests (`test:`) | Code |
|---|---|---|---|
| Inspection Major defects | INS-01..06, CAPA-11..14 | `7bb1691` (20 failing tests) | `60ef419` INS-06, `8df476e` INS-02, `c49d85b` INS-03, `53589d1` INS-04, `50f1b7a` INS-01, `fda0f78` INS-05; PR #28 |
| M3 design decisions in the contract | B0 1-9 | | `dd3882c` |
| Inspection Minor defects | INS-07, 09, 10, 15 (CAPA-16) | `595875a` | `74b2452`; PR #29 |
| Test adequacy on the real database | INS-11..14 (CAPA-15), TC-04-03 | `595875a` (verification tests) | none needed; see section 4 |
| INS-08 | | | resolved in `74b2452` (no `exclude_id` at approval) and by reschedule |
| Refactoring | INS-16, 17, 18 | unchanged | `3f2e0b1`; PR #29 |
| Reschedule (FR-07) | FR-07 | `21364f9` (26 failing tests) | `0b6f7bf`; PR #30 |
| Pylint configuration for tests, CI step | CAPA-06 | | `02e1549`; PR #31 |

One test-only correction, `83cbfc4`: my own locked-database fixture opened its session with the
default `expire_on_commit=True`, unlike the application after the INS-02 fix, so the fixture kept a
lock and could not count rows. It changes the fixture only, never an assertion.

## 2. Red-green evidence

Each `test:` commit was run before its code commit and failed for the stated reason:

- `7bb1691`: 20 failed, 206 passed. Reasons: `DID NOT RAISE InvalidBookingTime` (INS-01),
  `DID NOT RAISE UnauthorizedOperation` and `list_pending()` takes no actor (INS-04),
  `RuntimeError: publisher is down` escaping (INS-03), other user's `id` returned (INS-05),
  `BEGIN IMMEDIATE` and `SELECT` after `COMMIT` (INS-02), `DataStoreUnavailable` missing and
  `OperationalError: database is locked` at `repository.py:117` (INS-06).
- `595875a`: 9 failed, 249 passed (INS-07 no `set_status` call, INS-09 history and event 1 s apart
  with a ticking clock, INS-10 `TypeError: can't compare offset-naive and offset-aware datetimes`,
  INS-15 cancel of an unknown status allowed). The other new tests pass at once and are labelled as
  verification tests in the commit message.
- `21364f9`: 26 failed (no `reschedule`, `set_interval`, `user_role`, or route).
- After each code commit: whole suite green, Pylint `app` 10.00/10. 285 passed on the booking build
  `0b6f7bf`; 291 passed on the integrated build `ec7f303` after the merges.

## 3. Coverage of my package

`python -m pytest --cov=app --cov-branch` on the integrated build `ec7f303` (291 passed). My
package's rows are the same as on the booking build `0b6f7bf`; only the project total changed
(1227 statements there).

| File | Statements | Missed | Branches | Partial | Cover |
|---|---|---|---|---|---|
| `app/bookings/service.py` | 168 | 0 | 36 | 0 | 100% |
| `app/bookings/repository.py` | 70 | 2 | 2 | 0 | 97% |
| `app/bookings/router.py`, `schemas.py`, `models.py`, `publisher.py` | 114 | 0 | 4 | 0 | 100% |
| Whole project | 1234 | 21 | 106 | 6 | 98% |

The final project figures are in Bilal's test execution report on the tagged build.

## 4. Concurrency and injected failures I own

**Concurrency (QR-03, R1).** Three races on a file database, two threads per slot released by a
`threading.Barrier`, 100 slots each (`tests/bookings/test_concurrency.py`):
direct request vs direct request; admin approval of a PENDING booking vs direct request (INS-12);
reschedule vs new request (FR-07). Each asserts exactly one winner per slot and zero overlapping
CONFIRMED pairs by SQL. The file ran 10 times on `0b6f7bf`: 10 of 10 passed.

Boundary tests on the real SQL (`tests/bookings/test_repository.py`, INS-11, INS-14), with a mutation
check: changing any of the four `<` in the two overlap queries to `<=` makes a test fail (4 of 4
killed). In M2 the inspection showed that the same change on the two `find_confirmed_overlaps`
lines left all 207 tests passing.

**Injected failure 1: locked database** (`tests/bookings/test_repository_failures.py`, INS-06).
Another connection holds SQLite's write lock (our first flush waits 100 ms and fails) or a read
transaction (our COMMIT fails). The repository rolls back, logs at ERROR and raises
`DataStoreUnavailable`; the API answers 503 `{"error": "DataStoreUnavailable"}`, nothing is stored,
and the next request succeeds once the lock is gone. Before the fix the request ended in an
unhandled `OperationalError` (HTTP 500) with no log line from bookings.

**Injected failure 2 (shared with Danish).** A publisher that raises after the commit
(`RaisingPublisher`, INS-03): the request returns the committed booking and the service logs the
failure. Danish's notification-store tests cover the subscriber side.

**No SQL after COMMIT (INS-02).** A `before_cursor_execute` trace on the API shows the last
statement of a booking request and of an approval is the COMMIT. Before the fix, building the
response reloaded the booking in a new `BEGIN IMMEDIATE` transaction that held the write lock until
the request ended.

## 5. SOLID and patterns in my module

- **Dependency Inversion / Interface Segregation:** `BookingService` still receives its repository,
  facility lookup, role policies, publisher and clock through the constructor, typed with Protocols.
  M3 added only the three methods reschedule and INS-07 need (`set_status`, `set_interval`,
  `user_role`), and the unit tests still run on fakes.
- **Single Responsibility:** SQLAlchemy errors are handled only in `BookingRepository`
  (`_writing`), so the service never imports SQLAlchemy (contract, M3 decision 1).
- **Strategy (FR-06):** reschedule validates the new slot with the *owner's* policy, so an admin
  moving a student's booking cannot exceed the student's 2 h limit (API test
  `test_admin_reschedule_of_a_students_booking_applies_the_students_limit`).
- **Observer:** events are built before the commit and published after it; the
  `EventPublisher.publish` no-raise rule is now part of the Protocol, and the service guards it too.
  This rule is the stated reason for the one `broad-exception-caught` suppression in
  `app/bookings/service.py`.

## 6. Deviations from M1/M2, with the reason

1. `expire_on_commit=False` on the application session factory (`app/core/db.py`) and the test
   session (INS-02): the default reloads committed objects in a new locking transaction.
2. `DataStoreUnavailable` (503) added to the shared exceptions (INS-06).
3. `list_pending(actor)` and `schedule(facility_id, day, actor)` take the caller (INS-04, INS-05);
   the schedule returns `ScheduleSlotOut`, where `id` and `user_id` are null for other users'
   bookings.
4. `BookingRepository.user_role` reads `users.role` so the owner's policy applies on reschedule. It
   reads another module's table; the alternative, a user lookup Protocol owned by Users, was more
   code for one query.
5. Known gap, not fixed in bookings: a lock that is already held at the first query of a request
   is met in the facility lookup (`app/facilities/lookup.py`), which does not convert database
   errors, so that case still gives HTTP 500 instead of 503. Nothing is stored, so the data stays
   consistent (checked on `ec7f303`). Raised with the facilities owner as issue #39, after the
   code freeze.

## 7. Refactoring evidence (my smell for the refactoring criterion)

**Smells:** duplicated code (the `NotFound` raise twice in the service; the overlap predicate twice
in the repository, INS-16); one collaborator with three names (INS-17); a misleading docstring
(INS-18). Duplicated logic can drift: fixing a boundary in one copy of the overlap rule and not the
other would make the schedule and the conflict check disagree.

**Before** (`74b2452`):

```python
# app/bookings/repository.py, find_confirmed_overlaps
query = select(Booking).where(
    Booking.facility_id == facility_id,
    Booking.status == BookingStatus.CONFIRMED,
    Booking.start_at < end,
    start < Booking.end_at,
)
# app/bookings/repository.py, confirmed_on
select(Booking).where(
    Booking.facility_id == facility_id,
    Booking.status == BookingStatus.CONFIRMED,
    Booking.start_at < day_end,
    day_start < Booking.end_at,
)
# app/bookings/service.py, _get_visible and _get_pending
raise NotFound(f"Booking {booking_id} not found")   # twice
# class BookingStore(Protocol) ... repository: BookingStore ... self._store = repository
# """Stores and reads bookings ...; the caller commits."""  (but the class defines commit())
```

**After** (`3f2e0b1`):

```python
@staticmethod
def _confirmed_overlapping(facility_id, start, end) -> Select[tuple[Booking]]:
    """The one overlap rule: the facility's CONFIRMED bookings that intersect [start, end)."""
    return select(Booking).where(
        Booking.facility_id == facility_id,
        Booking.status == BookingStatus.CONFIRMED,
        Booking.start_at < end,
        start < Booking.end_at,
    )
# find_confirmed_overlaps and confirmed_on both call _confirmed_overlapping
raise self._not_found(booking_id)   # one helper builds the NotFound
# class BookingRepositoryProtocol(Protocol) ... repository: ... self._repository = repository
# """Writes are only staged (flushed); the service ends the transaction through commit()."""
```

**Measured difference:**

| Measure | Before `74b2452` | After `3f2e0b1` |
|---|---|---|
| Copies of the overlap predicate in `repository.py` | 2 | 1 |
| `NotFound(...)` constructions in `service.py` | 2 | 1 |
| Names for the store collaborator in `service.py` | 3 (`repository`, `_store`, `BookingStore`) | 1 family (`repository`, `_repository`, `BookingRepositoryProtocol`) |
| Radon, `app/bookings` | all A | all A (average 1.60) |
| Tests | 258 passed | 258 passed, no test edited |

The INS-11 mutation tests now guard the single predicate for both uses.

## 8. CI evidence for my branches

GitHub Actions runs (all `success`): push runs #85 (`dd3882c`), #86 (`3f2e0b1`), #87 (`0b6f7bf`),
#88 (`02e1549`), #89 (docs); pull-request runs #90 (PR #28), #91 (PR #29), #92 (PR #30), #93
(PR #31).

On `develop`, after Danish reviewed and merged the four pull requests on 5 Dec (merge commits, no
conflicts): #102 (PR #28, `850b05d`), #103 (PR #29, `490bd88`), #104 (PR #30, `b3737a3`), #105
(PR #31, `75dd824`), and #112 on the integrated build `ec7f303`. All successful.
