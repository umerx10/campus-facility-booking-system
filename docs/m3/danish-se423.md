# M3 SE423 section: Danish Ahmed (2023172)

Scope in M3: one refactoring in User and Access (FR-01), my part of CAPA-07, and two
failure-injection tests for Notifications (FR-10). Every claim names the file or commit that shows
it. Numbers come from the final run on `develop` at `f94d17d` (6 Dec 2026).

## 1. Refactoring: the stored password-hash format (`app/users/security.py`)

Commit `d311347` (`refactor:`), PR #27, merged by Bilal as `ec7f303`.

| | Before (`d5e3cd5`) | After (`d311347`) |
|---|---|---|
| Smell | Magic value: `verify_password` checked `len(parts) != 4` and split on a literal `"$"`, while `hash_password` built the same format with its own literals | `HASH_SEPARATOR = "$"` and `HASH_FIELD_COUNT = 4` are defined once and used by both functions |
| Pylint `app/users` | 9.95 (R2004 magic-value-comparison at `security.py:86`) | 10.00 |
| Radon `verify_password` | A (4) | A (4) |
| Tests | 207 passed | 207 passed, no test edited |

Why it matters: the two functions build and parse the same stored text, so the format now has one
definition and the writer and reader cannot drift apart.

## 2. CAPA-07: long lines in my test files

Commit `8b0193d` (`fix: CAPA-07 ...`), PR #27. The four lines over 100 characters in
`tests/conftest.py` and `tests/notifications/test_subscriber.py` (SA-10) were wrapped without
changing behaviour. Pylint (`--rcfile=tests/pylintrc`) reports no C0301 in these files.

## 3. Failure injection in Notifications

Commit `707a0bc` (`test:`), PR #33, merged by Bilal as `bc7646f`.
File: `tests/notifications/test_failure_injection.py`.

| Scenario | Injected failure | What the test checks |
|---|---|---|
| The notification store fails during a real booking | `DROP TABLE notifications` while the app runs, then `POST /bookings` | The booking is still 201 CONFIRMED; exactly one ERROR is logged with the traceback and the booking id; after the table is recreated, the next booking is notified again |
| The database is locked during delivery | A second connection holds `BEGIN IMMEDIATE`; the worker's busy timeout is 200 ms | The delivery fails cleanly (the worker's future returns, no exception escapes), "database is locked" is logged, and after the lock is released the next event is delivered |

Both tests passed on their first run: they verify behaviour that was already built in M2
(`NotificationSubscriber` catches `SQLAlchemyError`, logs it and never rolls back the booking). That
is why there is a `test:` commit with no `feat:` after it. To show the tests can fail, I changed
`except SQLAlchemyError` to `except UnsupportedEventError` in `app/notifications/subscriber.py`:
both tests failed, and the file was restored. M1.3 in `docs/m3/gqm.md` records the result: 0 new
defects found in Notifications.

## 4. Coverage of my packages (final run, `f94d17d`, 291 tests passed)

| Package | Statements | Branches |
|---|---|---|
| `app/users` | 181 / 191 (94.8%) | 14 / 22 |
| `app/notifications` | 156 / 160 (97.5%) | 8 / 10 |

Most of the uncovered `app/users` lines are `seed.py` `main()`, the command-line entry point that
prints the demo accounts; `seed_demo_users` itself is tested in `tests/users/test_seed.py`.

## 5. SOLID and pattern integrity

- Factory (`NotificationFactory`) and Observer (`BookingEventPublisher` -> `NotificationSubscriber`)
  are unchanged from M2.
- The failure tests needed no production change because the subscriber receives its session
  factory and executor through the constructor (DIP): the tests passed a session factory with a
  short busy timeout and an executor that keeps the futures.
- The refactoring kept `verify_password` at complexity A (4) and changed no public signature.

## 6. Deviations

- The QR-05 usability pilot was withdrawn by the team in M3 as out of scope: the system is
  delivered as an API service with no end-user interface (see RTM v3).
- My SE431 work in M3 (GQM and the moderator audit of INS-01..18) is in `docs/m3/gqm.md` and
  `docs/m3/audit.md`.
