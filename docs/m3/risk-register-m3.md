# CFBS Milestone 3: Final Risk Register

**Owner:** Hussnain Abbas (SE423 M3 lead)
**Course:** SE431 Software Quality Assurance, Milestone 3
**Base:** the M2 register (SE431 M2 report, risk table; `docs/m2/risk-register-m2.md`), R1 to R9
**Evidence builds:** two builds are named throughout, and their numbers are never mixed.

- *Booking build* `0b6f7bf`: the head of `feature/bookings-reschedule` before it was merged.
  **285 tests.** The concurrency runs, the mutation check and the red-green counts were measured here.
- *Integrated build* `ec7f303`: `develop` on 5 Dec after pull requests #26 to #31, #33, #34, #35 and
  #27. **291 tests** (the 285, plus Danish's 2 failure-injection tests and Umer's 4 approval-flow
  tests), Pylint 10.00/10, CI run #112.

> No number in this file is an estimate unless it is labelled as one. The final numbers on the
> tagged build are in the test execution report.

## 1. Method

Unchanged from M1 and M2, so the three milestones can be compared:

- Probability (P) and impact (I): Low 1, Medium 2, High 3.
- Priority = P x I: 1-2 Low, 3-4 Medium, 6-9 High.
- Residual risk is the priority we estimate after the mitigation in place at M3. It is a
  judgement, and each row states the evidence it rests on.
- A risk is **Closed** only when its mitigation is implemented *and* verified by a test, review,
  inspection follow-up or CI run that can be pointed to. Otherwise it stays **Open** or **Monitored**.

## 2. Register

| ID | Risk | P | I | Priority | Owner | M1 status | M2 status | M3 status | Residual (M3) |
|---|---|---|---|---|---|---|---|---|---|
| R1 | Double booking under concurrent requests | 2 | 3 | 6 High | Hussnain | Identified | Mitigated, verified for direct requests (100 pairs, 0 overlaps); approval path untested (INS-11, INS-12) | **Closed**: direct, approval and reschedule races all verified | 1 Low |
| R2 | Unauthorized approval or data access | 2 | 3 | 6 High | Danish (Hussnain for the booking service) | Identified | Mitigated at the API; two service gaps found (INS-04, INS-05) | **Closed**: both service gaps fixed in PR #28, reviewed and merged by the inspection moderator | 2 Low |
| R3 | Insufficient TDD evidence or coverage | 2 | 3 | 6 High | Umer | Identified | Mitigated: 14 test-to-code pairs, 97.9% coverage | **Monitored**: test-first commits continue; coverage 98% on the integrated build | 1 Low |
| R4 | Database inconsistency on failure | 2 | 3 | 6 High | Hussnain | Identified | Partly mitigated; no rollback, log or domain error on failure (INS-06), re-lock after commit (INS-02) | **Closed**: booking writes fail cleanly (PR #28); notification-store failure covered by Danish's tests (PR #33) | 2 Low |
| R5 | Unclear requirements or scope growth | 2 | 2 | 4 Med | Bilal | Identified | Controlled; FR-07 reschedule deferred to M3 | **Closed**: FR-07 implemented; M3 design decisions written in the contract | 1 Low |
| R6 | Integration or merge conflicts | 2 | 2 | 4 Med | Umer | Identified | Occurred, small (AI-log conflicts, PR #19) | **Monitored**: M3 PRs touch shared files (see R11) | 2 Low |
| R7 | Missing SQA artifacts near deadline | 2 | 3 | 6 High | Umer | Identified | Reduced; all M2 SQA files delivered | **Open**: three of the M3 documents are merged, the others are in review or not pushed (6 Dec) | 3 Med |
| R8 | Late implementation and integration of dependent modules | 3 | 3 | 9 High | Bilal | (new in M2) | Occurred; integration verified on 19 Nov | **Occurred**, mitigated: late start (see R10); dependent work ordered so others built on merged fixes | 4 Med |
| R9 | Local and CI environments differ | 2 | 2 | 4 Med | Umer | (new in M2) | Open; Windows blocked SQLAlchemy's compiled extension | **Occurred**, mitigated: a Python 3.10 machine cannot install the pinned SQLAlchemy; documented in the README | 2 Low |
| R10 | Deadline compression in the last days of M3 | 3 | 3 | 9 High | Hussnain | (new in M3) | (new in M3) | **Occurred**, mitigated: all code pull requests merged before the freeze | 4 Med |
| R11 | Defect rework changes shared files other members build on | 2 | 3 | 6 High | Hussnain | (new in M3) | (new in M3) | **Mitigated**: shared changes named, reviewed by Danish, tests updated in the same PR | 2 Low |

Status words used in the M3 column: **Closed** (mitigation implemented and verified, see section
1), **Monitored** (mitigation works, the risk can return), **Occurred, mitigated** (the event
happened in M3 and was contained), **Mitigated** (did not occur), **Open** (not yet resolved).

## 3. Mitigation effectiveness (M3 evidence)

### R1 Double booking under concurrent requests (Closed)

**Mitigation.** Every transaction starts with `BEGIN IMMEDIATE` (`app/core/db.py`), so an overlap
check and the write that follows it cannot interleave with another writer.

**Evidence from M3.** M2 verified only direct requests. The inspection found that the approval path
and the overlap boundaries were never tested on the real database (INS-11, INS-12). M3 adds:

| Check | Test | Result (local, 10 runs on `0b6f7bf`) |
|---|---|---|
| Two direct requests for the same slot, 100 slots | `tests/bookings/test_concurrency.py::test_competing_requests_confirm_exactly_one_booking_per_slot` | 10/10 pass; 100 CONFIRMED, 0 overlapping CONFIRMED pairs |
| Admin approval of a PENDING booking racing a direct request, 100 slots | `...::test_approval_racing_a_direct_request_confirms_exactly_one_booking_per_slot` | 10/10 pass; exactly one winner per slot, 0 overlapping pairs |
| Reschedule racing a new request for the same free slot, 100 slots | `...::test_reschedule_racing_a_new_request_lets_exactly_one_take_the_slot` | 10/10 pass; exactly one booking at the slot, 0 overlapping pairs |
| Overlap boundaries on the real SQL (touching both sides, equal, inside, containing, one minute in) | `tests/bookings/test_repository.py` | pass |
| Mutation check: each of the four `<` in the two overlap queries changed to `<=` | `tests/bookings/test_repository.py` | 4 of 4 mutants killed (in M2, 0 of 2 tested mutants were killed) |

CI on `develop` after the merges: runs #102 (PR #28), #103 (PR #29), #104 (PR #30) and #112
(`ec7f303`, the integrated build), all successful. The three races run in every CI run.

**Effectiveness.** High: all three paths that can confirm a slot are now exercised under real
contention, and the boundary mutants that survived in M2 now fail a test. Residual 1 Low: the
tests use SQLite on one machine; a change of database engine would reopen this risk.

### R2 Unauthorized approval or data access (Closed)

**Evidence from M3.**
- INS-04: `confirm_pending`, `reject_pending` and `list_pending(actor)` now refuse non-admin actors
  inside `BookingService`, not only at the router. Tests: six cases (student and faculty for each
  operation) in `tests/bookings/test_booking_service.py`; fix commit `53589d1`, tests `7bb1691`.
- INS-05: `GET /bookings/schedule` returns `id` and `user_id` only for the caller's own bookings
  or to an administrator. Tests in `tests/bookings/test_booking_api.py`; fix `fda0f78`.
- Verification: PR #28 was reviewed, approved and merged by Danish, the inspection moderator, on
  5 Dec (merge `850b05d`, CI run #102). Umer's approval-flow test on the real database
  (`tests/approvals/test_approval_flow.py::test_student_cannot_approve_pending_booking`, PR #35)
  passes on the integrated build. Danish's audit (`docs/m3/audit.md`) records the defect-by-defect
  follow-up; it was still in review when this register was written.

**Effectiveness.** High for the two defects found. Residual 2 Low: authorization is now checked
in two layers, but tokens stay valid for 60 minutes after a role change (accepted in M2,
`app/core/deps.py`).

### R3 Insufficient TDD evidence or coverage (Monitored)

**Evidence from M3.** Every M3 change in bookings is a `test:` commit that fails for the stated
reason, followed by `fix:`/`feat:` commits, then a `refactor:` commit with no test edits:
`7bb1691` -> `60ef419`..`fda0f78`; `595875a` -> `74b2452` -> `3f2e0b1`; `21364f9` -> `0b6f7bf`.
Test count: 207 (M2 baseline `d5e3cd5`) -> 285 on the booking build `0b6f7bf` -> 291 on the
integrated build `ec7f303`. Coverage on the integrated build (`pytest --cov=app --cov-branch`,
local run): 98% total (1234 statements, 21 missed; 106 branches, 6 partial);
`app/bookings/service.py` 100% of 168 statements and 36 branches. Final project numbers come from
Bilal's test execution report on the tagged build.

**Effectiveness.** High. Residual 1 Low.

### R4 Database inconsistency on failure (Closed)

**Evidence from M3.**
- INS-06 (`60ef419`): `BookingRepository` catches `SQLAlchemyError` on every flush and commit,
  rolls back, logs at ERROR and raises `DataStoreUnavailable` (HTTP 503).
- Injected failure, locked database: `tests/bookings/test_repository_failures.py`. A second
  connection holds a write lock (the first flush fails) or a read transaction (the commit fails);
  in both cases the repository rolls back, logs, raises `DataStoreUnavailable`; the API answers
  503, stores nothing, and the next request succeeds once the lock is released. 4 tests pass.
- INS-02 (`8df476e`): sessions keep loaded values after commit and the event is built before the
  commit, so a committed request no longer takes the write lock again. Verified by a statement
  trace on the API: no SQL after `COMMIT` for a booking request and an approval.
- INS-03 (`c49d85b`): a failing publisher is logged and the committed booking is returned.
- Second injected failure (PR #33, Danish, `tests/notifications/test_failure_injection.py`): the
  booking is kept when the notification store fails, and a delivery during a database lock fails
  cleanly and the worker recovers. Both pass on the integrated build.

**Effectiveness.** High: in every injected failure the database holds either the whole booking or
nothing. Residual 2 Low, an error-reporting limitation and not an inconsistency: when another
writer already holds the lock at the *first* statement of a request, the failure is met in the
facility lookup (`app/facilities/lookup.py`), which does not convert database errors. That request
gets HTTP 500 instead of 503; nothing is stored (checked on `ec7f303`). Raised with the facilities
owner as issue #39 after the code freeze.

### R5 Unclear requirements or scope growth (Closed)

FR-07 reschedule, deferred in M2, is implemented (`21364f9` tests, `0b6f7bf` code) with the rules
agreed before coding and recorded as M3 design decisions in `docs/architecture-contract.md`
(`dd3882c`). No new requirement was added in M3. Residual 1 Low.

### R6 Integration or merge conflicts (Monitored)

The booking work was split into three dependent branches merged in order, so each later branch
built on reviewed code:

| PR | Content | Merge commit | Merged (5 Dec, UTC) | CI on `develop` |
|---|---|---|---|---|
| #28 | Major fixes INS-01 to INS-06, contract | `850b05d` | 13:57 | #102 |
| #29 | Minor fixes, refactor | `490bd88` | 13:58 | #103 |
| #30 | Reschedule (FR-07) | `b3737a3` | 13:59 | #104 |
| #31 | Pylint on tests in CI (CAPA-06) | `75dd824` | 14:00 | #105 |

All four were approved and merged by Danish with merge commits and no conflicts, on top of Umer's
policies refactor (#26). The other members' pull requests (#33, #34, #35, #27) merged after them
without conflicts, and the branch holding this register merged `develop` cleanly. No conflict
occurred in M3 so far; the risk stays Monitored until the documents and the release merge are done.
Residual 2 Low.

### R7 Missing SQA artifacts near deadline (Open)

The M3 documents are due on 6 Dec (team plan). Status on 6 Dec, at the time of writing:

| Document | Status |
|---|---|
| SQAP, RTM v3, CAPA log | merged (PR #34, 5 Dec) |
| Risk register (this file), README, booking section | in review (PR #32) |
| GQM, audit, usability pilot | written on branch `docs/danish-m3`, no pull request yet |
| Test execution report | not pushed yet |

Residual 3 Medium until all of them are merged.

### R8 Late implementation and integration of dependent modules (Occurred, mitigated)

See R10 for the cause. Mitigation applied: the Major fixes, on which Umer's approval-flow test and
Bilal's schedule test cases depend, were finished and merged first (PR #28, 13:57 UTC on 5 Dec);
Umer's approval-flow tests merged on top of them the same afternoon (PR #35, 14:28 UTC). Residual
4 Medium.

### R9 Local and CI environments differ (Occurred, mitigated)

On 5 Dec a team machine with Python 3.10 as default could not install the pinned `SQLAlchemy==2.1.4`
(pip offered only 2.1.0b3 and older). A virtual environment on the same machine's Python 3.11.7
installed every pinned package and ran the suite (207 passed on `d5e3cd5`). CI uses Python 3.12.
The M3 README states the supported versions (3.11 or later) and the fix for the blocked compiled
extension. Residual 2 Low.

### R10 Deadline compression in the last days of M3 (new; Occurred, mitigated)

**Cause.** M3 implementation started on 5 Dec instead of the planned 3 Dec; on 5 Dec `develop` was
still at the M2 head `d5e3cd5` (20 Nov) with no M3 branch pushed.
**Impact.** Less time for review, CI evidence and rehearsal; risk of untested or unreviewed merges.
**Mitigation.** Work in the agreed order; keep test-first commits even under time pressure; push
partial but green work rather than nothing; move the code freeze only as far as the documents allow.
**Effectiveness.** Medium. Every code pull request opened by the freeze (5 Dec, 23:59) was reviewed
and merged on 5 Dec with a successful CI run on `develop`: #26, #28 to #31, #33, #35 and #27 (runs
#102 to #112). What the compression cost: the documents listed under R7 are later than planned, one
corrective change (CAPA-08, PR #36) and issue #39 were still open after the freeze, and review time
per pull request was short. Residual 4 Medium.

### R11 Defect rework changes shared files (new, mitigated)

**Cause.** Fixing INS-02, INS-03, INS-04 and INS-06 changes shared code: `app/core/db.py`
(`expire_on_commit=False`), `app/core/exceptions.py` (`DataStoreUnavailable`),
`app/core/interfaces.py` (no-raise rule), `tests/conftest.py`, Umer's `PendingBookingActions`
(`list_pending(actor)`) and its test, and `.github/workflows/ci.yml` (CAPA-06).
**Mitigation.** Each shared change is named in its pull request and reviewed by Danish (skeleton
author) and the module owner; the decisions are written in the contract before others build on
them; the full suite runs on every commit. **Effectiveness:** High. All 285 tests passed on the
booking build `0b6f7bf`, including every other member's existing tests. Danish approved pull
requests #28 to #31. The work that others built on the changed files afterwards (Danish's
failure-injection tests, Umer's approval-flow tests) merged without rework, and all 291 tests pass
on the integrated build `ec7f303`. Residual 2 Low.

## 4. Summary

| | M1 | M2 | M3 |
|---|---|---|---|
| Risks tracked | 7 | 9 | 11 |
| High priority | see M1 report | 6 | 8 (R10, R11 new) |
| Closed | 0 | 0 | 4 (R1, R2, R4, R5) |
| Monitored or mitigated | | | 6 (R3, R6, R8, R9, R10, R11) |
| Open | | | 1 (R7) |
| Occurred during the milestone | 0 | 2 (R6, R8) | 3 (R8, R9, R10) |

## 5. References

- SE431 M2 report, risk table and CAPA log; `docs/m2/risk-register-m2.md`
- Fagan inspection of `app/bookings/` (22 Nov), defects INS-01 to INS-18
- `docs/architecture-contract.md`, section "M3 design decisions"
- Tests: `tests/bookings/test_concurrency.py`, `test_repository.py`, `test_repository_failures.py`,
  `test_booking_service.py`, `test_booking_api.py`; `tests/notifications/test_failure_injection.py`;
  `tests/approvals/test_approval_flow.py`
- Pull requests #26 to #35 and issue #39 on GitHub; CI runs #102 to #112 on `develop`
