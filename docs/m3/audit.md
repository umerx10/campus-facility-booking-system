# Final audit: inspection follow-up and CAPA verification (M3)

Auditor: Danish Ahmed (moderator of the Fagan inspection held 22 Nov 2026). Scope: the 18 defects
INS-01..INS-18 found in `app/bookings/service.py` and `app/bookings/repository.py` at `cc31ade`
(CAPA-11..CAPA-16, owner Hussnain), and the open static-analysis CAPA items CAPA-06..CAPA-08. The
CAPA log (`docs/m3/capa-log.md`) takes its closure status from this audit.

Audit date: 6 Dec 2026, after the code freeze, on `develop` at `ec7f303`, again at `f94d17d`, and
finally at `ca5a3ea` (after the CAPA-08 correction).

## 1. Verification method

A defect is verified as fixed only when all of these hold:

1. **Test first.** A `test:` commit adds a test that targets the defect, before the `fix:` commit.
2. **Fails before the fix.** The test fails for the reason the defect log gives, on the inspected
   build `cc31ade` (throwaway worktree: `git worktree add --detach <dir> cc31ade`, check out the
   `tests/` folder of the test commit, run it, remove the worktree). Where the test module also
   imports code added by an earlier fix, so it cannot be collected on `cc31ade`, the test is run on
   its own `test:` commit, the build just before its fix.
3. **Passes on the fix.** The test passes on the `fix:` commit, and the whole suite and Pylint stay
   green in CI on the merged pull request.
4. **Reviewed.** The fix reached `develop` through a pull request reviewed and merged by the
   moderator.

For a defect fixed by refactoring or documentation only (no behaviour change), steps 1 and 2 are
replaced by a review of the diff against the defect description and a full suite run before and
after. For a test-gap defect (the code was right but no test checked it), the new test must pass on
`cc31ade` and must fail on a seeded fault (mutant) that the old suite missed.

## 2. Inspection defects

All fixes arrived through PR #28 (merge `850b05d`: `7bb1691` to `fda0f78`) and PR #29 (merge
`490bd88`: `595875a` to `3f2e0b1`), both merged by the moderator on 5 Dec 2026 with CI green.
Reschedule (FR-07), which uses `exclude_id` (INS-08), arrived through PR #30 (merge `b3737a3`).

| ID | Sev. | CAPA | Required action | Test commit | Fix commit | Fails before the fix | Passes on fix | Status |
|---|---|---|---|---|---|---|---|---|
| INS-01 | Major | CAPA-11 | Reject approval of a slot that has started | `7bb1691` | `50f1b7a` | Yes, on `cc31ade`: `DID NOT RAISE InvalidBookingTime` | Yes | Closed |
| INS-02 | Major | CAPA-12 | No SQL after the commit when building the event and response | `7bb1691` | `8df476e` | Yes, on `cc31ade`: statement trace after COMMIT is `BEGIN IMMEDIATE` + `SELECT ... bookings` (request and approve); session factory has `expire_on_commit=True` | Yes | Closed |
| INS-03 | Major | CAPA-12 | Guard and log the post-commit publish; no-raise rule in `EventPublisher` | `7bb1691` | `c49d85b` | Yes, on `cc31ade`: the publisher's `RuntimeError` reaches the caller after the commit | Yes | Closed |
| INS-04 | Major | CAPA-13 | Admin check inside `BookingService` for approval operations | `7bb1691` | `53589d1` | Yes, on `cc31ade`: `DID NOT RAISE UnauthorizedOperation` for student and faculty | Yes | Closed |
| INS-05 | Major | CAPA-13 | Schedule hides other users' booking ids | `7bb1691` | `fda0f78` | Yes, on `cc31ade`: another student's booking id is returned (`assert 2 is None`) | Yes | Closed |
| INS-06 | Major | CAPA-14 | Roll back, log and raise a domain error on database failure | `7bb1691`, `83cbfc4` | `60ef419` | Yes, on `cc31ade`: no `DataStoreUnavailable`; a locked database gives a raw `OperationalError` instead of 503 | Yes, see O1 | Closed |
| INS-07 | Minor | CAPA-16 | Explicit status update in `BookingStore` | `595875a` | `74b2452` | Yes: repository test on `cc31ade` (`no attribute 'set_status'`); service test on `595875a` (status not written through the store) | Yes | Closed |
| INS-08 | Minor | CAPA-16 | `exclude_id` used only where it takes effect (reschedule) | `595875a` (`test_exclude_id_leaves_out_that_confirmed_booking_only`) | `74b2452`; used by reschedule `0b6f7bf` | Review: `confirm_pending` no longer passes `exclude_id`; reschedule passes it for the moved CONFIRMED booking | Yes | Closed |
| INS-09 | Minor | CAPA-16 | One clock reading per change | `595875a` | `74b2452` | Yes, on `595875a`: history and event times differ by one tick, for create, confirm, reject and cancel | Yes | Closed |
| INS-10 | Minor | CAPA-16 | Timezone-aware input converted, not `TypeError` | `595875a` | `74b2452` | Yes, on `595875a`: `TypeError: can't compare offset-naive and offset-aware datetimes` | Yes | Closed |
| INS-11 | Minor | CAPA-15 | Overlap boundary tests on the real database (kills both `<=` mutants) | `595875a` | none (test gap) | Tests pass on `cc31ade` (code was right). Mutants: 0 of 2 killed at M2, 2 of 2 killed on `ec7f303` | Yes | Closed |
| INS-12 | Minor | CAPA-15 | Approval on the real repository; approval-race test | `595875a`; also `a1e111e` (PR #35) | none (test gap) | Race test passes on `cc31ade`: exactly one CONFIRMED booking per slot, 100 slots | Yes | Closed |
| INS-13 | Minor | CAPA-15 | Tests for the untested branches | `595875a` | none (test gap) | Tests pass on `cc31ade`. `service.py` branch coverage on `ec7f303`: 36 of 36 | Yes | Closed |
| INS-14 | Minor | CAPA-15 | Fake uses the real overlap rule; midnight boundary tests | `595875a` | none (test gap) | Fake's day rule now `[00:00, next 00:00)` like the real query (was `start.date() == day`). Midnight tests pass on `cc31ade`; each kills one overlap mutant | Yes | Closed |
| INS-15 | Minor | CAPA-16 | Cancel uses an allow-list | `595875a` | `74b2452` | Yes, on `595875a`: `DID NOT RAISE BookingConflict` for a status outside the allow-list | Yes | Closed |
| INS-16 | Minor | CAPA-16 | One helper each for the not-found raise and the overlap predicate | review | `3f2e0b1` | Review: `_not_found` in the service, `_confirmed_overlapping` in the repository | 258 passed before and after | Closed |
| INS-17 | Minor | CAPA-16 | One name for the store | review | `3f2e0b1` | Review: `repository` / `_repository` / `BookingRepositoryProtocol` throughout | 258 passed before and after | Closed |
| INS-18 | Minor | CAPA-16 | Repository docstring states who ends the transaction | review | `3f2e0b1` | Review: docstring now says writes are only flushed and the service ends the transaction | 258 passed before and after | Closed |

Suite results at each step (full suite, local run): 20 failed / 206 passed on `7bb1691`, then 16, 13,
12, 10, 2, 1 and 0 failures after `60ef419`, `8df476e`, `83cbfc4`, `c49d85b`, `53589d1`, `50f1b7a`
and `fda0f78`; 9 failed on `595875a`, 0 failed (258 passed) on `74b2452` and `3f2e0b1`. Each fix
commit closed only the failures of its own defect; the one test that stayed red after its fix is
explained in O1.

### Observations

- **O1 (INS-06).** The recovery test `test_booking_succeeds_again_after_the_lock_is_released` still
  failed after the INS-06 fix, because its fixture opened a default session that ran SQL after the
  commit (the INS-02 symptom) and kept the write lock. `83cbfc4` changed the fixture to match the
  application's session factory (`expire_on_commit=False`). This is a test change after a fix; the
  commit states the reason and the assertions were not weakened, so it is accepted.
- **O2 (INS-07, 09, 10, 15).** The service tests for these defects import `ScheduleSlot`, which the
  INS-05 fix added, so they cannot be collected on `cc31ade`. They were run on `595875a` instead, as
  allowed by step 2.

## 3. Other open CAPA items

| CAPA | Finding | Owner | Evidence | Status |
|---|---|---|---|---|
| CAPA-06 | Pylint false positives in test code (SA-04, SA-05) | Hussnain | `02e1549`, PR #31 (`75dd824`): `tests/pylintrc` disables SA-04 and SA-05 with a reason each; CI writes and uploads `pylint-tests.txt`. On `ec7f303`: tests rated 9.87, no SA-04/SA-05 messages. See O3 | Closed |
| CAPA-07 | Five test lines over 100 characters (SA-10) | Danish, Bilal | Danish's four lines: `8b0193d`, PR #27 (`ec7f303`), no C0301 left in those files. Bilal's line `tests/integration/test_wiring.py:87` (101 characters on `ca5a3ea`): wrapped in `bad905e`, PR #48; on the merge result of PR #48, Pylint `tests` (`--rcfile=tests/pylintrc`) reports no C0301 and the integration test passes | Closed |
| CAPA-08 | Three policy suppressions without a reason | Umer | `3e94cc4` removed one blank line only. PR #36 (merge `f94d17d`): a reason above `_DurationLimitPolicy` only. PR #44 (`998c7d4`, merge `e5f0823`): a reason on the other three, but their docstrings deleted (Pylint `app` 9.97, 3 × C0115). PR #45 (`3d7928b`, merge `ca5a3ea`): docstrings restored. On `ca5a3ea` all four suppressions give a reason, Pylint `app` 10.00, 291 passed. See O4 | Closed |

### Observations

- **O3 (CAPA-06).** The INS-02 test added a new false positive of the SA-05 kind:
  `tests/core/test_skeleton.py:201` E1101 `Instance of 'sessionmaker' has no 'kw' member`. CI runs
  test Pylint with `--exit-zero`, so it does not fail the build. It should be triaged in the test
  execution report.
- **O4 (CAPA-08).** The title of `3e94cc4` says the reason was stated, but the diff does not add one.
  The follow-up PR #36 justified one suppression of four, removed the docstring of
  `_DurationLimitPolicy`, and replaced the subclass docstrings with ones that no longer state the
  2 h and 4 h limits. PR #44 added the three reasons but deleted the class docstrings, which the
  contract requires on every public class; CI stayed green because it runs Pylint with
  `--exit-zero`. PR #45 restored the docstrings, now stating the 2 h and 4 h limits, and the audit
  re-run on `ca5a3ea` confirmed the correction.

## 4. Final-build checks

Run on `develop` at `ec7f303`, local, Python venv of the project. Re-run on `f94d17d` (after PR #36)
and on `ca5a3ea` (after PR #45): the same results, coverage 1135 of 1156 statements and 94 of 106
branches.

| Check | Result |
|---|---|
| Full suite | 291 passed |
| Pylint `app` | 10.00 |
| Pylint `tests` (`--rcfile=tests/pylintrc`) | 9.87 |
| Overlap mutants (`<` to `<=` on each side of the predicate in `_confirmed_overlapping`) | 2 of 2 killed (each by one INS-11 touching test and one INS-14 midnight test) |
| Coverage, `app/bookings/service.py` | 100% statements, 36 of 36 branches |
| Coverage, `app` total | 1156 statements, 21 missed; 106 branches, 6 partial |
| CI on the merge commits `850b05d`, `490bd88`, `b3737a3`, `75dd824`, `ec7f303` | `test` job: success |

## 5. Audit result

- Inspection defects: **18 of 18 closed** (6 of 6 Major, 12 of 12 Minor). Every behaviour fix
  (INS-01..07, 09, 10, 15) had a failing test committed before it; the test-gap defects
  (INS-11..14) have tests that pass on the correct code and kill the faults the M2 suite missed; the
  refactoring items (INS-08, 16..18) were checked by review with the suite unchanged. CAPA-11..16
  are therefore closed.
- Time to fix: inspection 22 Nov 2026, Major fixes merged 5 Dec 2026 (PR #28): 13 days.
- CAPA-06: closed. CAPA-08: closed after PR #45 (O4). CAPA-07: closed after PR #48.
- To repeat on `m3-final`: section 4.
