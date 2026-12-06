# M3 test execution report (Muhammad Bilal)

Final execution of the CFBS test suite, coverage, static analysis and the measured quality
requirements on the frozen M3 code. Every number below was copied from tool output on
6 Dec 2026. Owner of V-10 (coverage), VAL-10 (QR-02) and VAL-11 (QR-07) in `docs/m3/sqap.md`.

## 1. Build under test

| Item | Value |
|---|---|
| Application code | `develop` at `ca5a3ea` (merge of PR #45), full hash `ca5a3eaff524a9e56ecdb41b67a83b5230947651` |
| Executed commit | `19e85d5` on `docs/bilal-m3` = `ca5a3ea` + three test-only commits (`bad905e` CAPA-07, `9233f1d` TC-02-08, `19e85d5` QR-02 workload). `app/` is byte-identical to `ca5a3ea` |
| Later `develop` | `0054bc1` (PR #47) changes only `docs/m3/audit.md` and `docs/m3/gqm.md`; `app/` and `tests/` are unchanged from `ca5a3ea`, so these results apply to it |
| Environment | Ubuntu 22.04.5 LTS (Linux 6.8) VM on the tester's laptop; Python 3.12.16 |
| Key packages | fastapi 0.143.0, starlette 1.7.0, SQLAlchemy 2.1.4, pydantic 2.14.0, PyJWT 2.15.1, uvicorn 0.54.0, pytest 9.1.1, pytest-cov 7.1.0, pylint 4.1.4, radon 6.0.1 (all pinned in `requirements.txt`) |
| CI | GitHub Actions job `test` (ubuntu-latest, Python 3.12) runs Pylint on `app` and `tests` and the suite with coverage on every push and pull request |

The final figures on the `m3-final` tag are re-run by the release manager after the tag; the
application code there is expected to equal `ca5a3ea`, so the results should match.

## 2. Commands

```
python -m pytest -rs
python -m pytest --cov=app --cov-branch --cov-report=term
python -m coverage json            # exact statement and branch counts below
python -m pytest -s tests/facilities/test_performance.py      # QR-02 figures (3 runs)
python -m pytest tests/bookings/test_concurrency.py tests/bookings/test_repository_failures.py tests/notifications/test_failure_injection.py tests/integration   # 3 runs
python -m pylint app
python -m pylint tests --rcfile=tests/pylintrc
python -m radon cc app -s -a
```

## 3. Suite result

**293 collected, 293 passed, 0 failed, 0 skipped, 0 errors** (1 warning: Starlette's deprecation
notice for `httpx` in `TestClient`, not a test problem). Run time 21.6 s with coverage.

| Test package | Tests | Module owner |
|---|---|---|
| `tests/core` | 17 | Danish |
| `tests/users` | 31 | Danish |
| `tests/facilities` | 64 | Bilal |
| `tests/bookings` | 125 | Hussnain |
| `tests/approvals` | 37 | Umer |
| `tests/notifications` | 18 | Danish |
| `tests/integration` | 1 | Bilal |
| **Total** | **293** | |

## 4. Coverage (V-10, QR-06)

From `coverage json` on the run above (statement and branch coverage measured separately).

| Scope | Statements covered | Statement % | Branches covered | Branch % |
|---|---|---|---|---|
| Whole application (`app/`) | 1213 / 1234 | **98.3%** | 94 / 106 | **88.7%** |
| `app/core` | 119 / 123 | 96.7% | 4 / 4 | 100% |
| `app/users` | 188 / 198 | 94.9% | 14 / 22 | 63.6% |
| `app/facilities` | 269 / 270 | 99.6% | 20 / 22 | 90.9% |
| `app/bookings` | 350 / 352 | 99.4% | 42 / 42 | 100% |
| `app/approvals` | 77 / 77 | 100% | 4 / 4 | 100% |
| `app/notifications` | 166 / 170 | 97.6% | 8 / 10 | 80.0% |
| **Core business logic** (13 files, below) | **635 / 642** | **98.9%** | **74 / 78** | **94.9%** |

Core business logic = the services, policies, repositories, lookup and event classes that hold the
rules: `users/service.py`, `users/security.py`, `facilities/service.py`, `facilities/lookup.py`,
`facilities/repository.py`, `bookings/service.py`, `bookings/repository.py`, `bookings/publisher.py`,
`approvals/policies.py`, `approvals/service.py`, `notifications/factory.py`,
`notifications/subscriber.py`, `notifications/service.py`. Routers, schemas, models, the seed
script and engine setup are excluded from this figure (they are in the whole-application row).

Uncovered lines (21): `users/seed.py` 40-47, 51 (the command-line `main`); `core/db.py` 66-68, 70
(production `get_session`, replaced in tests); `notifications/subscriber.py` 76-78;
`bookings/repository.py` 150, 155; `facilities/lookup.py` 60 (the `get_facility_lookup` FastAPI
dependency); `notifications/setup.py` 28; `users/security.py` 57.

**QR-06 met:** core business-logic coverage 98.9% statements / 94.9% branches, against the
>= 60% target.

## 5. Quality requirements measured on this build

QR-05 is withdrawn by M3 change request (see `docs/m3/rtm-v3.md`) and is not part of this report.

| QR | Target | Result | Evidence | Verdict |
|---|---|---|---|---|
| QR-01 | FR-01..FR-10 acceptance rules hold | 293 of 293 tests pass, including the black-box cases TC-01..TC-08 (`docs/m2/bilal-blackbox.md`), reschedule (FR-07) and the approval flow on the real database (`tests/approvals/test_approval_flow.py`) | Section 3 | **Met** |
| QR-02 | 20 simulated users: >= 95% of availability requests within 2 s | 3 runs x 200 requests (20 users x 10). p50 27.2 / 20.4 / 34.2 ms; **p95 749.6 / 632.4 / 672.6 ms**; max 1630.6 / 1328.9 / 1331.2 ms; **200/200 within 2 s in every run** | `tests/facilities/test_performance.py` (`19e85d5`) | **Met** |
| QR-03 | Zero overlapping confirmed bookings in 100 competing pairs, incl. approval races | Three race tests, 100 slots each: direct request vs direct request, approval vs direct request, reschedule vs new request. Exactly one winner per slot; SQL self-join finds 0 overlapping CONFIRMED pairs. 3 of 3 repeated runs passed | `tests/bookings/test_concurrency.py` | **Met** |
| QR-04 | All tested unauthorized admin actions denied; no plaintext passwords | 20 assertions of 401/403 across users, facilities, bookings, approvals and notifications tests all pass; passwords stored as PBKDF2-SHA256 with random salt (`tests/users/test_security.py`) | Section 3 | **Met** |
| QR-06 | Core coverage >= 60%; booking/policy complexity <= 10 | Core 98.9% / 94.9%; Radon: 282 blocks, all grade A, highest 5 (`BookingService.reschedule`) | Sections 4, 6 | **Met** |
| QR-07 | Fresh supported Python setup within 15 min, excluding download | Fresh clone of `19e85d5` into an empty folder, Python 3.12.16: clone 3.8 s, `python -m venv` 2.0 s, `pip install -r requirements.txt` from the downloaded wheels 3.9 s, first `python -m pytest` 15.0 s (293 passed). **Total excluding download: 24.7 s.** Package download, excluded by the requirement, took 35.1 s | Section 2 commands, run log | **Met** |
| QR-08 | No event-contract mismatches between booking events and consumers | Integration test (real lifespan: booking -> event -> stored notification) and notification tests pass, 19 of 19; failure injection keeps the booking when the notification store fails | `tests/integration/`, `tests/notifications/` | **Met** |

Robustness (failure scenarios, 3 of 3 runs passed): locked database during a booking write gives
503 `DataStoreUnavailable` with rollback and recovery after release
(`tests/bookings/test_repository_failures.py`); notification-store failure and database lock
during delivery leave the booking intact and the worker recovers
(`tests/notifications/test_failure_injection.py`).

## 6. Static analysis on this build

| Tool | Result |
|---|---|
| `pylint app` | **10.00/10** |
| `pylint tests --rcfile=tests/pylintrc` | 9.88/10; **no C0301 (line-too-long) message left**; remaining messages are the test-double and fixture patterns already triaged in `docs/m2/hussnain-static-analysis.md` |
| `radon cc app -s -a` | 282 blocks, all grade A, average 1.44, highest 5 (`BookingService.reschedule`), then 4 |

## 7. Corrective actions verified here

| CAPA | Action | Evidence on this build | Status |
|---|---|---|---|
| CAPA-07 | Wrap `tests/integration/test_wiring.py:87` (101 characters) | `bad905e`; Pylint on tests reports no C0301; the integration test passes | **Closed** |
| CAPA-05 | Final integrated coverage and concurrency evidence | Sections 3-5 of this report | **Closed** |

New defects found during this execution: **none observed**.

Issue #39 (facilities owner's decision): when another writer already holds the database lock at
the first statement of a request, the facility lookup (`app/facilities/lookup.py`) does not convert
the database error, so that request gets HTTP 500 instead of 503. Nothing is stored, so data stays
consistent. It stays a documented limitation for this release (README, risk register): a code change
after the freeze would re-open review and re-test of every booking path for an error-code
difference only.

## 8. Black-box trace update

TC-02-08 (capacity 10000) is now implemented:
`tests/facilities/test_facility_api.py::test_boundary_valid_facility_input_is_accepted[capacity 10000 (TC-02-08)]`
(`9233f1d`). TC-04-03 (one-minute booking) is implemented by
`tests/bookings/test_booking_api.py::test_one_minute_booking_is_accepted`. All 49 test cases in
`docs/m2/bilal-blackbox.md` now have an implementing test.
