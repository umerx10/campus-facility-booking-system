# Campus Facility Booking System (CFBS)

[![CI](https://github.com/umerx10/campus-facility-booking-system/actions/workflows/ci.yml/badge.svg?branch=develop)](https://github.com/umerx10/campus-facility-booking-system/actions/workflows/ci.yml)

Joint semester project for SE423 (Software Construction and Development) and SE431 (Software
Quality Assurance). CFBS lets students and faculty book campus facilities (labs, halls, sports
grounds) for a time slot. It prevents double bookings, applies role-based limits, sends restricted
facilities through administrator approval, and notifies users when their bookings change.

## Modules and owners

| Module | Package | Requirements | Owner |
|---|---|---|---|
| User and Access | `app/users/` | FR-01 login, roles | Danish Ahmed |
| Facility Management | `app/facilities/` | FR-02 facilities, hours, maintenance blocks; FR-03 schedule | Muhammad Bilal |
| Booking and Scheduling | `app/bookings/` | FR-03, FR-04 request, FR-05 no overlap, FR-07 cancel and reschedule, FR-09 history | Muhammad Hussnain Abbas |
| Approval and Policies | `app/approvals/` | FR-06 role limits, FR-08 approval of restricted facilities | Muhammad Umer |
| Notifications | `app/notifications/` | FR-10 | Danish Ahmed |
| Shared skeleton | `app/core/` | database, errors, interfaces, events, roles | written by Danish; changes reviewed |

Milestone leads: M1 Umer; M2 Bilal (SE423) and Umer (SE431); M3 Hussnain (SE423) and Umer (SE431).

## Architecture

Layers, from the outside in: router -> service -> policy / domain -> repository -> SQLAlchemy
models. Routers only validate input and return schemas; services receive their collaborators
through the constructor, typed with `typing.Protocol` (`app/core/interfaces.py`), so unit tests use
small fakes; all SQL is in `repository.py` files. The binding rules, including the M3 design
decisions, are in [`docs/architecture-contract.md`](docs/architecture-contract.md).

Design patterns:

| Pattern | Kind | Where | Problem it solves |
|---|---|---|---|
| Factory | creational | `app/notifications/factory.py` | one place builds the right notification for each booking event |
| Strategy | behavioural | `app/approvals/policies.py` | role-specific booking limits without if/elif chains in the booking service |
| Observer | behavioural | `app/bookings/publisher.py` -> `app/notifications/subscriber.py` | bookings publish events after commit; notifications subscribe without bookings knowing them |

Concurrency: every database transaction starts with `BEGIN IMMEDIATE` (`app/core/db.py`), so the
overlap check and the write that confirms, approves or reschedules a booking run under SQLite's
write lock. Notifications are written asynchronously on a small thread pool after the booking
commits.

When the database stays locked longer than the 5 s `busy_timeout`, no booking is half-saved in any
case. The status code depends on where the lock is met:

- **503** `DataStoreUnavailable`: the lock is met in a booking write (the first flush or the
  COMMIT). The booking repository rolls back, logs the error and raises the domain error.
- **500**: another writer already holds the lock when the request starts, so the first statement
  of the request, a read in another module (for a booking request, the facility lookup), fails
  before the booking repository is reached. This is a known limitation, tracked as issue #39.

## Setup

Requires **Python 3.11 or later** (CI uses 3.12). Python 3.10 cannot install the pinned
`SQLAlchemy==2.1.4`.

Windows PowerShell:

```powershell
git clone https://github.com/umerx10/campus-facility-booking-system.git
cd campus-facility-booking-system
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Linux / macOS:

```bash
git clone https://github.com/umerx10/campus-facility-booking-system.git
cd campus-facility-booking-system
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

**Windows: "DLL load failed ... Application Control policy has blocked this file".** Some managed
Windows machines block SQLAlchemy's compiled extension. Reinstall it from source:

```powershell
$env:DISABLE_SQLALCHEMY_CEXT = '1'
python -m pip install --force-reinstall --no-deps --no-binary sqlalchemy --no-cache-dir sqlalchemy==2.1.4
```

## Run the application

```
python -m app.users.seed
python -m uvicorn app.main:app --reload
```

The seed creates three demo users if they are missing (development passwords, local demo only):
`admin@cfbs.local` / `admin-dev-pass`, `faculty@cfbs.local` / `faculty-dev-pass`,
`student@cfbs.local` / `student-dev-pass`. The database is `cfbs.db` in the current folder (set
`CFBS_DATABASE_URL` to use another one); tables are created at start-up.

Open http://127.0.0.1:8000/docs, call `POST /auth/login`, copy the token into "Authorize".

Main endpoints:

| Area | Endpoints |
|---|---|
| Users | `POST /auth/login`, `GET /users/me`, `GET /users` (admin) |
| Facilities | `POST /facilities`, `PATCH /facilities/{id}`, `POST /facilities/{id}/deactivate`, `PUT /facilities/{id}/hours`, `POST /facilities/{id}/blocks` (admin); `GET /facilities`, `GET /facilities/{id}`, `GET /facilities/{id}/schedule?date=` |
| Bookings | `POST /bookings`, `GET /bookings/me`, `GET /bookings/schedule?facility_id=&date=`, `POST /bookings/{id}/cancel`, `POST /bookings/{id}/reschedule`, `GET /bookings/{id}/history` |
| Approvals (admin) | `GET /approvals/pending`, `POST /approvals/{id}/approve`, `POST /approvals/{id}/reject` |
| Notifications | `GET /notifications`, `PATCH /notifications/{id}/read` |

Times are ISO 8601. Times with an offset are converted to UTC; times without one are taken as UTC.
Intervals are half-open `[start, end)`, so back-to-back bookings are allowed.

## Tests and quality checks

```
python -m pytest
python -m pytest --cov=app --cov-branch --cov-report=term-missing
python -m pylint app
python -m pylint tests --rcfile=tests/pylintrc
python -m radon cc app -s -a
```

Run the commands from the repository root. Tests use an in-memory database, or a temporary file
database for the concurrency tests; they never touch `cfbs.db`.

CI ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)) runs on every push and pull request:
installs the pinned requirements on Python 3.12, runs Pylint on `app` and `tests`, runs the suite
with coverage, and uploads `pylint-report.txt`, `pylint-tests.txt` and `coverage.xml`.

## How we work

- Branches: `main` (released milestones), `develop` (integration), `feature/*`, `fix/*`,
  `refactor/*`, `test/*`, `docs/*`, `chore/*` from `develop`.
- Test-first: a `test:` commit with failing tests, then `feat:`/`fix:` with the code, then optional
  `refactor:` with the tests unchanged. Never squashed.
- Every pull request into `develop` has a reviewer from the review ring and a green CI run, and is
  merged with a merge commit. Milestone baselines are tagged: `m2-baseline`, `m3-final`.
- AI assistance is recorded in [`docs/ai-usage-log.md`](docs/ai-usage-log.md).

## Documentation

- [`docs/architecture-contract.md`](docs/architecture-contract.md): architecture rules and M3 design decisions
- [`docs/m2/`](docs/m2/): M2 V&V plan, RTM v2, black-box and white-box designs, static analysis, CAPA log, risk register
- [`docs/m3/`](docs/m3/): M3 SQAP, RTM v3, test execution report, GQM, audit, CAPA log, risk register, members' sections

## Status

Milestone 3: all five modules complete and integrated, including reschedule (FR-07).
