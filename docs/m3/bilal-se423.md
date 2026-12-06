# M3 SE423 section: Muhammad Bilal (2023392)

Scope in M3: the Facility Management module (FR-02, FR-03) at release, my CAPA-07 correction, two
test additions (TC-02-08 and the QR-02 workload), the final test execution and fresh-install check,
the merges I made, and the decision on issue #39. Every claim names the file or commit that shows
it. Numbers come from `docs/m3/test-execution-report.md` (application code `ca5a3ea`, 6 Dec 2026).

## 1. Facility Management at release

The module is unchanged in `app/facilities/` since M2 (`073a630`, `e8b1959`): facility CRUD with
deactivation, weekly operating hours, maintenance blocks, the daily schedule and
`SqlFacilityLookup`, the `FacilityLookup` implementation the booking service uses for approval,
request and reschedule checks.

| Measure (final run) | Value |
|---|---|
| Tests in `tests/facilities` | 64, all passing |
| Statement coverage `app/facilities` | 269 / 270 (99.6%) |
| Branch coverage `app/facilities` | 20 / 22 (90.9%) |
| Highest Radon complexity | 4, grade A (`SqlFacilityLookup.is_within_hours`, `FacilityRepository.update`) |
| Pylint `app` | 10.00/10 |

## 2. CAPA-07: my long test line

Commit `bad905e` (`fix:`). `tests/integration/test_wiring.py:87` was 101 characters (SA-10). It is
now a `query` variable and the `scalars` call on two lines; the test's behaviour is unchanged and it
passes. Pylint on the tests (`--rcfile=tests/pylintrc`) reports no C0301 left, so CAPA-07 is closed.

## 3. Test additions

| Commit | Test | Why |
|---|---|---|
| `9233f1d` (`test:`) | TC-02-08: capacity 10000 is accepted (`test_boundary_valid_facility_input_is_accepted[capacity 10000 (TC-02-08)]`) | The last black-box case of my M2 design without a test. It passed on its first run: `FacilityCreate` has no upper bound on capacity by design, so no `feat:` commit follows |
| `19e85d5` (`test:`) | QR-02 workload, `tests/facilities/test_performance.py` | 20 threads released by a `threading.Barrier`, 10 availability requests each through the real app and a file database, each request with its own session; asserts every response is 200 and p95 <= 2 s, and prints p50, p95 and max. Result over 3 runs: p95 632-750 ms, 200/200 within 2 s |

The workload measures the system as it is: every request opens a `BEGIN IMMEDIATE` transaction
(the M2 thread-safety strategy), so concurrent reads queue for the write lock. That queueing is
what produces the ~1.3-1.6 s maximum; the 95th percentile stays well under the 2 s target.

## 4. Final execution and fresh install

`docs/m3/test-execution-report.md`: 293 of 293 tests pass; whole-application coverage 98.3% of
statements and 88.7% of branches; core business logic 98.9% / 94.9%; all 282 Radon blocks grade A;
QR-01, 02, 03, 04, 06, 07 and 08 met on the build. Fresh install from an empty folder took 24.7 s
excluding package download (QR-07).

## 5. Integration and merges

Merged with "Create a merge commit": PR #33 (Danish's notification failure-injection tests,
`bc7646f`) and PR #27 (Danish's users refactoring and his CAPA-07 lines, `ec7f303`).

## 6. Issue #39: decision

Raised by Hussnain after the freeze: if another writer already holds the database lock at the first
statement of a request, that statement is the facility lookup, which does not convert
`OperationalError`, so the request gets HTTP 500 instead of the booking module's 503
`DataStoreUnavailable`. Nothing is stored and the data stays consistent.

Decision: **kept as a documented limitation for this release** (README, `docs/m3/risk-register-m3.md`).
The fix itself is small (catch `SQLAlchemyError` in `SqlFacilityLookup`, roll back, log, raise
`DataStoreUnavailable`), but it changes a module every booking path depends on after the code
freeze, which would re-open review and re-test of those paths for a difference in the error code
only.
