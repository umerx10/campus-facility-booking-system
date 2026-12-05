# Final audit: inspection follow-up and CAPA verification (M3)

Auditor: Danish Ahmed (moderator of the Fagan inspection held 22 Nov 2026). Scope: the 18 defects
INS-01..INS-18 found in `app/bookings/service.py` and `app/bookings/repository.py` at `cc31ade`
(CAPA-11..CAPA-16, owner Hussnain), and the open static-analysis CAPA items CAPA-06..CAPA-08. The
CAPA log (`docs/m3/capa-log.md`) takes its closure status from this audit.

## 1. Verification method

A defect is verified as fixed only when all of these hold:

1. **Test first.** A `test:` commit adds a test that targets the defect, before the `fix:` commit.
2. **Fails on the inspected build.** The test fails on `cc31ade` for the reason the defect log
   gives (checked on a throwaway worktree: `git worktree add --detach <dir> cc31ade`, copy the test
   in, run it, remove the worktree).
3. **Passes on the fix.** The test passes on the `fix:` commit, and the whole suite and Pylint stay
   green in CI on the merged pull request.
4. **Reviewed.** The fix reached `develop` through a pull request reviewed by the moderator.

For a defect fixed by refactoring or documentation only (no behaviour change), steps 1 and 2 are
replaced by a review of the diff against the defect description.

## 2. Inspection defects

| ID | Sev. | CAPA | Required action | Test commit | Fix commit | Fails on `cc31ade` | Passes on fix | Status |
|---|---|---|---|---|---|---|---|---|
| INS-01 | Major | CAPA-11 | Reject approval of a slot that has started | | | | | Open |
| INS-02 | Major | CAPA-12 | No SQL after the commit when building the event and response | | | | | Open |
| INS-03 | Major | CAPA-12 | Guard and log the post-commit publish; no-raise rule in `EventPublisher` | | | | | Open |
| INS-04 | Major | CAPA-13 | Admin check inside `BookingService` for approval operations | | | | | Open |
| INS-05 | Major | CAPA-13 | Schedule hides other users' booking ids | | | | | Open |
| INS-06 | Major | CAPA-14 | Roll back, log and raise a domain error on database failure | | | | | Open |
| INS-07 | Minor | CAPA-16 | Explicit status update in `BookingStore` | | | | | Open |
| INS-08 | Minor | CAPA-16 | `exclude_id` used only where it takes effect (reschedule) | | | | | Open |
| INS-09 | Minor | CAPA-16 | One clock reading per change | | | | | Open |
| INS-10 | Minor | CAPA-16 | Timezone-aware input converted, not `TypeError` | | | | | Open |
| INS-11 | Minor | CAPA-15 | Overlap boundary tests on the real database (kills both `<=` mutants) | | | | | Open |
| INS-12 | Minor | CAPA-15 | Approval on the real repository; approval-race test | | | | | Open |
| INS-13 | Minor | CAPA-15 | Tests for the untested branches | | | | | Open |
| INS-14 | Minor | CAPA-15 | Fake uses the real overlap rule; midnight boundary tests | | | | | Open |
| INS-15 | Minor | CAPA-16 | Cancel uses an allow-list | | | | | Open |
| INS-16 | Minor | CAPA-16 | One helper each for the not-found raise and the overlap predicate | | | | | Open |
| INS-17 | Minor | CAPA-16 | One name for the store | | | | | Open |
| INS-18 | Minor | CAPA-16 | Repository docstring states who ends the transaction | | | | | Open |

## 3. Other open CAPA items

| CAPA | Finding | Owner | Evidence | Status |
|---|---|---|---|---|
| CAPA-06 | Pylint false positives in test code (SA-04, SA-05) | Hussnain | | Open |
| CAPA-07 | Five test lines over 100 characters (SA-10) | Danish, Bilal | Danish's four lines: `8b0193d`; Bilal's line (`tests/integration/test_wiring.py:87`): | Partly done |
| CAPA-08 | Three policy suppressions without a reason | Umer | | Open |

## 4. Audit result

To be completed after the code freeze.
