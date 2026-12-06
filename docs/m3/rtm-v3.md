# CFBS Milestone 3 - Requirements Traceability Matrix (RTM v3)

**Prepared by:** Muhammad Umer (SE431 M3 lead)  
**Status:** Working draft - update on the frozen M3 build, after PR review and test execution  
**Source baseline:** M1 RTM v1, `docs/m2/rtm-v2.md`, and observed `develop` baseline `d5e3cd5` (207 tests passed locally, Pylint 10.00/10).
**Final baseline:** `m3-final` - **PENDING** (must be populated only after the tag exists).

## 1. Purpose and status criteria

Trace functional requirements FR-01 through FR-10 and quality requirements QR-01 through QR-08 to code, executable tests, defects/CAPA, owners and final verification. This is a *draft*, not a claim that the final M3 system has passed acceptance. Status terms:

- **Implemented at M2 baseline:** demonstrated by existing implementation and the M2 integrated regression; new M3 changes may still be pending.
- **Partial:** a required feature or verification remains outstanding.
- **Pending final M3 verification:** do not claim acceptance until the test execution report on frozen `develop` / `m3-final` confirms it.
- **Closed defect:** only when a fix commit and verification evidence have been recorded in `docs/m3/capa-log.md` and the final audit.

## 2. Functional requirements (FR-01 to FR-10)

| ID | Requirement | Owner and implementation | Test cases and executable evidence | Related inspection/CAPA | Status at draft | Final evidence to add |
|---|---|---|---|---|---|---|
| FR-01 | Role authentication and authorization | Danish; `app/users/`, `app/core/deps.py` | TC-01 series; `tests/users/` | Authorization review and final audit | Implemented at M2 baseline; final security acceptance pending | Frozen-build test IDs/results, CI link |
| FR-02 | Admin facility management | Bilal; `app/facilities/` | TC-02 series; `tests/facilities/test_facility_api.py`; add **TC-02-08** (capacity 10000) | CAPA-07 (affected test style, where applicable) | Implemented at M2 baseline; TC-02-08 pending confirmation | Exact test node, result and commit |
| FR-03 | Facility hours, blocks and availability | Bilal + Hussnain; `app/facilities/`, `app/bookings/` | TC-03 series; facility schedule API tests; booking schedule tests | **INS-05** (other users' booking identifiers exposure) | Implemented at M2 baseline; M3 privacy fix and regression pending | Permission matrix, PR, passing schedule tests |
| FR-04 | Submit booking requests | Hussnain; `app/bookings/service.py`, `app/bookings/router.py` | TC-04 series; `tests/bookings/test_booking_service.py`, `test_booking_api.py`; add **TC-04-03** (one-minute booking) | **INS-03**, **INS-06**, **INS-09**, **INS-10** as relevant to requests | Implemented at M2 baseline; M3 fixes pending | Locked-DB 503 and publisher-failure tests, commits |
| FR-05 | Reject overlap and maintenance conflicts | Hussnain + Bilal; `app/bookings/repository.py`, `service.py`, `app/facilities/lookup.py` | TC-05 series; `tests/bookings/test_concurrency.py`, `tests/facilities/test_lookup.py`; real-DB overlap/mutation tests | **INS-11**, **INS-12**, **INS-14**, approval race | Implemented at M2 baseline; expanded M3 race evidence pending | 100-run approval race result, SQL check, CI |
| FR-06 | Student/faculty/admin booking duration policies | Umer; `app/approvals/policies.py` | TC-06 series; `tests/approvals/test_policies.py` | **CAPA-08** (Pylint suppression justification); M3 policy refactor | Implemented; **PR #26 merged**, commits `93e92e3`, `3e94cc4` | Final frozen-build policy results |
| FR-07 | Authorized cancel and reschedule | Hussnain; `app/bookings/service.py`, `router.py` | TC-07 series; existing cancellation tests; **reschedule service/API and two-thread race tests planned** | **INS-08** (self-exclusion overlap); invalid transitions | **Implemented: reschedule merged in PR #30**, final release verification pending | FR-07 PR/commit, cases, final pass |
| FR-08 | Approve/reject restricted bookings | Umer + Hussnain; `app/approvals/service.py`, `router.py`, `app/bookings/service.py` | TC-08 series; `tests/approvals/test_approval_service.py`, `test_approval_api.py`; **real database `tests/approvals/test_approval_flow.py` (4 passed, PR #35)** | **INS-01** (past approval), **INS-04** (service-level admin enforcement) | Implemented at M2 baseline; Major fixes and U2 tests merged, PRs #28 and #35 | Real DB status, history, notification and authorization results |
| FR-09 | Booking state/history | Hussnain; `app/bookings/repository.py`, `service.py`, `router.py` | TC-09 series; booking service/history API tests; planned additional TC-09-xx | **INS-07**, **INS-09**, **INS-13**, **INS-15** as relevant | Implemented at M2 baseline; final history tests pending | History atomicity and timestamp evidence |
| FR-10 | In-app event notifications | Danish; `app/notifications/`, `app/bookings/publisher.py` | TC-10 series; `tests/notifications/`, `tests/integration/`; M3 failure-injection tests | **INS-03** (publisher failure), notification-store/locked-DB scenarios | Implemented at M2 baseline; failure-injection verification pending | Event delivery/recovery tests, CI, defect disposition |

**Inspection disposition:** All INS-01..INS-18 defects were independently verified closed in `docs/m3/audit.md` on the audited build; use that document for exact INS-to-CAPA mappings.

## 3. Quality requirements (QR-01 to QR-08)

| ID | Acceptance target from M1 | M3 owner | Verification / trace | Draft status | Final measurement / evidence |
|---|---|---|---|---|---|
| QR-01 | Functional suitability: FR-01 through FR-10 acceptance rules hold | All; Umer RTM coordinator | TC-01 through TC-10; Bilal's final execution report; demo | **Partial** until FR-07 and full acceptance complete | `PENDING`: pass/fail totals and unresolved cases |
| QR-02 | With 20 simulated users, at least 95% of availability requests finish within 2 seconds | Bilal | VAL-10 / QT-01; repeatable workload in `tests/facilities/test_performance.py`, p95 | **Pending M3 measurement** | `PENDING`: p50, p95, max, sample, machine, Python, commit |
| QR-03 | Zero overlapping confirmed reservations in 100 competing pairs, including approval races | Hussnain | QT-02; `tests/bookings/test_concurrency.py`, approval-race tests; direct SQL check | M2 direct competition tested; M3 approval race **pending** | `PENDING`: attempts, winners, overlapping pairs, reruns |
| QR-04 | All tested unauthorized admin actions denied; passwords never stored in plaintext | Danish/Umer | QT-03; users/auth and approval API/service negative cases; storage review | M2 tests exist; M3 INS-04 and privacy verification pending | `PENDING`: matrix tested and failures |
| QR-05 | System delivered as a REST API; end-user interface not in M1 scope | Umer (change control) | End-to-end use shown in the live demo | **Withdrawn (M3 change request)** | System delivered as a REST API; end-user interface not in M1 scope; end-to-end use shown in the live demo |
| QR-06 | At least 60% core business-logic coverage; booking/policy CC <= 10 | Bilal (measurement), all (code) | QT-05; pytest-cov (including branch), Radon, Pylint | M2 baseline: 98% whole-app statement coverage recorded at the earlier M2 baseline; **not final M3 core measure** | `PENDING`: core coverage, branch coverage, max CC, commit |
| QR-07 | Fresh supported Python setup within 15 minutes, excluding download time | Bilal | VAL-11 / QT-06; fresh clone/install/test checklist and CI timing | **Pending M3 measurement** | `PENDING`: start/end, exclusions, environment, run |
| QR-08 | No event-contract mismatches in defined booking notification/history integration tests | Danish/Hussnain | QT-07; `tests/integration/` and notification subscriber tests | M2 integration exists; final M3 failure tests pending | `PENDING`: pass counts, contract deviations, CI |

**Architecture deviation carried forward from M2:** Booking history is persisted transactionally with booking state changes rather than through a separate `HistorySubscriber`; events drive notifications. State the deviation consistently in SQAP, final reports and demo.

## 4. Defect and corrective-action traceability

| Issue group | Linked requirements | Responsible party | Close-out criteria | Current disposition |
|---|---|---|---|---|
| INS-01 to INS-06 (Major) | FR-03/04/05/08, QR-03/04/08 as applicable | Hussnain; Danish verified | PR #28 and targeted regression tests | **Closed: 6/6**, `docs/m3/audit.md` |
| INS-07 to INS-18 (Minor/test adequacy/refactor) | FR-04/05/07/09, QR-01/03/06 | Hussnain; Danish verified | PR #29/#30, targeted tests and refactor review | **Closed: 12/12**, `docs/m3/audit.md` |
| CAPA-06 | QR-06 / test lint | Hussnain | PR #31: test lint configured in CI | **Closed**, see `docs/m3/audit.md` |
| CAPA-07 | QR-06 / test style | Bilal | Remaining overlong line at `tests/integration/test_wiring.py:87` | **Open** pending fix, CI and reviewer verification |
| CAPA-08 | FR-06 / QR-06 | Umer | PR #36 merged; three remaining Strategy class explanations/docstrings on this reconciliation branch | **Correction in progress**, review and CI verification required |
| CAPA-11 to CAPA-16 (inspection groups) | INS-01..INS-18, exact groups in `docs/m3/audit.md` | Hussnain; Danish verified | Defect-by-defect tests, fixes and audit evidence | **Closed: all 18 findings** |

**Final authoritative source of closure:** `docs/m3/capa-log.md`, backed by `docs/m3/audit.md`. Do not assume all 18 inspection findings correspond one-to-one with CAPA numbers; retain the M2 grouping from the inspector's original report.

## 5. Freeze-day evidence checklist (complete before submission)

- [ ] Record frozen `develop` commit SHA and verify `m3-final` points to that reviewed release.
- [ ] Copy Bilal's **actual** test execution numbers, whole-app and *core* coverage, and case-level results to this RTM.
- [ ] Replace generic TC families with the exact IDs and pytest node IDs from Bilal's finalized black-box case ledger; add TC-07-xx / TC-09-xx.
- [ ] Record PRs, test-first commits and reviewed merges for FR-07 and M3 inspection fixes.
- [ ] Confirm U2 real-database approval-flow test results (history, status, notification, past slot, conflict, student 403).
- [ ] Reconcile all INS/CAPA statuses with Danish's final audit and Umer's final CAPA log; attach verifier and fix commit.
- [ ] Populate QR-02, QR-03, QR-06, QR-07 and QR-08 with measured values and evidence links.
- [ ] Record any failed/unexecuted case honestly, with disposition and risk rather than marking it passed.
- [ ] Cross-check final SQAP, final SE431 report and `docs/ai-usage-log.md` against the same baseline.

## 6. Evidence sources

- M1: approved requirements baseline and initial RTM/SQAP; see `docs/m2/rtm-v2.md` for carry-forward traceability.
- M2: `docs/m2/rtm-v2.md`, `docs/m2/umer-vv-plan.md`, `docs/m2/bilal-blackbox.md`, `docs/m2/hussnain-static-analysis.md`, `docs/m2/capa-log.md`.
- M3: `docs/m3/sqap.md`, `docs/m3/test-execution-report.md`, `docs/m3/audit.md`, `docs/m3/capa-log.md`, `docs/m3/risk-register-m3.md` (some may not exist yet).
- Source/tests: `app/`, `tests/`; Actions runs; reviewed PR/merge history; release tags `m2-baseline` and proposed `m3-final`.

**This is a draft traceability artifact, not a completed test-execution report. Final status must be verified against the released M3 build.**
