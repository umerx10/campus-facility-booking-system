# CFBS Milestone 3 - Final Software Quality Assurance Plan (SQAP)

**Project:** Campus Facility Booking System (CFBS)  
**Course:** SE431 - Software Quality Assurance  
**Prepared by:** Muhammad Umer (SE431 M3 Lead)  
**Version:** 0.1 - evidence-integration draft, 5 December 2026  
**Delivery deadline:** 7 December 2026  
**Status:** Draft; final verification and approvals depend on the `m3-final` baseline.

> **Evidence rule:** Planned activities are not reported as completed. The final report must use recorded test output, GitHub PR/CI links, defect verification and measurements from the frozen build. This plan follows the 16 sections in the M1 IEEE Std 730-2002 outline; it is a project-specific academic adaptation, not a claim of standards certification.

## 1. Purpose

This SQAP defines the quality assurance controls, responsibilities, verification, validation, records, and release criteria for CFBS. The system supports role-based authentication, facility management, availability, bookings, cancellation/rescheduling, administrator approval, booking history, and event-driven notifications (FR-01 through FR-10). Its priority hazards are double-booking, unauthorized actions, inconsistent status/history, and unreliable event delivery. The SQAP applies to `app/`, `tests/`, `docs/`, GitHub workflows, and the M3 demonstration. The M2 IEEE 1012-style V&V activities V-01 through V-10 and VAL-01 through VAL-11 are integrated in Sections 6-8 below rather than repeated as a separate plan.

## 2. Reference documents

| Reference | Role in this SQAP |
|---|---|
| `.claude-local/guidelines.txt` | Authoritative course rubric; private working source, not committed |
| M1 SE431 and SE423 report sources | Requirements FR-01..10, QR-01..08; initial 16-section SQAP; architecture and assumptions |
| `docs/architecture-contract.md` | Repository architecture, interface, error and coding rules; validate against final revision |
| `docs/m2/umer-vv-plan.md` | M2 verification/validation activities and exit criteria |
| `docs/m2/rtm-v2.md`, `docs/m2/capa-log.md` | Previous traceability and corrective action baselines; some statements are historical, not current |
| `docs/m2/*-whitebox.md`, `docs/m2/bilal-blackbox.md`, `docs/m2/hussnain-static-analysis.md` | M2 analysis and test designs |
| `docs/m3/rtm-v3.md`, `docs/m3/capa-log.md`, `docs/m3/test-execution-report.md`, `docs/m3/gqm.md`, `docs/m3/risk-register-m3.md`, `docs/m3/audit.md` | Final M3 evidence; currently awaiting integration as appropriate |
| `requirements.txt`, `.github/workflows/`, GitHub PRs and Actions | Pinned dependencies, CI, review and release evidence |

## 3. Management

M3 responsibilities and accountability:

| Member | Primary responsibility | Quality/review responsibility |
|---|---|---|
| Muhammad Umer | SE431 M3 lead; final SQAP, RTM v3, CAPA, SE431 report/presentation; approval-policy refactor and real-database approval flow tests | Review Hussnain's PRs; reconcile all SE431 evidence |
| Muhammad Hussnain Abbas | SE423 M3 lead; booking inspection fixes, FR-07 reschedule, concurrency/failure scenarios, release and demo | Final risk register; merge reviewed PRs, maintain green CI |
| Muhammad Bilal | Facilities refactor, boundary cases, test execution/coverage, performance and portability measurement | Review Danish's PRs; supply numeric evidence to SQAP and RTM |
| Danish Ahmed | User-module refactor; notification failure-injection; GQM; audit and usability pilot | Review Umer's PRs; verify inspected defects as moderator |

Review ring: Danish reviews Umer; Umer reviews Hussnain; Hussnain reviews Bilal; Bilal reviews Danish. Shared-file and inspection-defect changes additionally require Danish's review under the M3 coordination plan. PRs target `develop`, require one approval and green `test` CI, and are merged with merge commits. `main` contains approved baselines. The leads reconcile SE423/SE431 evidence before release.

**Milestone acceptance:** code freeze is planned for 5 Dec at 23:59 PKT, documentation/release baseline for 6 Dec at 21:00 PKT, and PDFs for 7 Dec at 12:00 PKT. These are internal targets; course submission follows the announced deadline.

## 4. Documentation

The team maintains requirements and design history, API and architecture contract, source/test code, automated execution reports, black-box and white-box records, inspection defect logs, CAPA, risk registers, RTMs, the AI-usage log, PR reviews, CI runs, and final course PDFs. Files are version-controlled; private working briefs and private report source material remain in `.claude-local/` and are **not** committed. The final README must describe the *implemented* system, supported setup and demo. Every factual statement in the final SE431 PDF must be traceable to a file, run, commit, or approved review.

## 5. Standards, practices, conventions and metrics

- **Process:** project-specific IEEE 730-style SQAP; IEEE 1012-inspired V&V; ISO/IEC 25010-aligned QR-01..08; lightweight ISO/IEC 29110/12207 ideas without certification claims.
- **Engineering:** Python 3.12 CI; FastAPI, SQLAlchemy/SQLite; `router -> service -> policy/domain -> repository -> models`; Protocol-typed collaborators; SQL confined to repositories; naive UTC and half-open booking intervals.
- **SCM and TDD:** new behavior/defect tests committed before code fixes; separate `test:` and `feat:`/`fix:` commits; behavior-preserving `refactor:` commits keep tests green; no squashing of TDD history; reviewer approval and green CI required.
- **Quality gates:** `python -m pytest`; `python -m pylint app` target 10.00/10; `python -m radon cc app -s` with booking/policy methods complexity at most 10; core business-logic coverage at least 60% on final frozen build using `pytest-cov`. Record statement and branch coverage separately, with the actual denominator and commit.
- **QR-02:** in a defined local 20-user availability workload, at least 95% of responses within 2 seconds.
- **QR-03:** zero overlapping confirmed bookings in 100 concurrent booking-pair scenarios, including approval races.
- **QR-04:** all tested unauthorized admin actions denied; no plaintext password storage.
- **QR-05:** at least 4 of 5 pilot users book without assistance.
- **QR-07:** fresh supported Python installation within 15 minutes, excluding dependency download time.
- **QR-08:** zero defined event-contract mismatches between booking events and consumers, with the documented transaction-owned history implementation treated as an architecture deviation.

**Observed local pre-M3 evidence:** On the user's `develop` baseline `d5e3cd5`, 207 tests passed with one dependency warning and Pylint 10.00/10. This is *not* the final M3 coverage, CI, or acceptance result. The M3 plan also records 98% statement coverage on its 3 Dec baseline; remeasure at `m3-final` before including the figure in final conclusions.

## 6. Software reviews and audits

- **V-01 / V-09:** review architecture/interface changes and every PR, checking requirement, tests, affected files, design contract, CI, security and rollback. Retain reviewer names, substantive comments and merge commits.
- **V-05 / V-06:** inspect Pylint, Radon, and basis-path/CFG analyses; each member verifies relevant paths, including negative authorization and conflict cases.
- **V-07:** the M2 Fagan-style booking inspection produced INS-01..INS-18 (6 Major, 12 Minor) according to the M3 brief. Danish performs the M3 follow-up audit. Link each finding to a fix commit and specific regression test; an inspection finding is **not closed** without verification.
- **CAPA audit:** examine CAPA-06..08 and CAPA-11..16, plus all other open items. New M3 defects receive unique IDs. Record unresolved findings, severity, owner, risk and acceptance authority.

**Final evidence location:** `docs/m3/audit.md`, `docs/m3/capa-log.md`, GitHub reviews, CI logs. **Status:** final audit and defect verification pending from owners.

## 7. Testing

The integrated test strategy retains M2 V&V IDs, now executed or reassessed on the frozen M3 build:

| Activity | Scope | Owner / evidence |
|---|---|---|
| V-02 unit/TDD | Roles, policies, services, event factory/subscriber, edge cases | Module owners; `tests/*`, test-first commits |
| V-03 integration/API | Authentication, facilities, bookings, approvals, history and notifications; real DB cases | Module owners; pytest API/integration files |
| V-04 concurrency | Direct booking races, approval-vs-direct-booking race, reschedule race | Hussnain; `tests/bookings/`, final test report |
| V-05 static / V-06 white-box | Pylint/Radon, CFGs, basis paths, regression | All owners; analysis files, CI output |
| V-08 traceability | FR-01..10 and QR-01..08 mapped to code, tests, outcomes, defects | Umer; `docs/m3/rtm-v3.md` |
| V-10 coverage | Statement, branch, and core-only coverage, all on frozen commit | Bilal; `docs/m3/test-execution-report.md` |
| Failure injection | Locked database/503; notification delivery failure; recovery | Hussnain and Danish; regression tests and logs |

**Validation plan (M2 VAL-01..11):** VAL-01 login, VAL-02 facility management, VAL-03 booking/conflict, VAL-04 role limits, VAL-05 cancellation/reschedule, VAL-06 approval/rejection, VAL-07 history, VAL-08 notifications, VAL-09 five-user pilot (Danish), VAL-10 timed availability load (Bilal), VAL-11 clean installation (Bilal). Reuse the acceptance targets in Section 5. A test counts as *executed and passed* only with a recorded actual result and frozen commit reference. The final report must list failed/skipped tests and their dispositions, not only the pass count.

**Test-exit criteria:** all mandatory flows demonstrate successfully; CI `test` green on target commit; no critical/high defect remains without approved justification; >=60% core coverage; required concurrency and failure scenarios verified; traceability complete; numerical QR targets either demonstrated or reported as not met with evidence.

## 8. Problem reporting and corrective action

Sources: pytest and CI failures, code review, static analysis, inspection, demo/pilot feedback and risk checks. Use CAPA records with ID, defect/INS linkage, discovery source, severity, steps to reproduce, owner, corrective and preventive measures, test ID, fix commit, independent verification, disposition, and closure date. `docs/m3/capa-log.md` must reconcile M2 CAPA-01..16 and any new M3 entries without changing historical facts.

**Closure rule:** an item is *closed* only when its correction is merged and a targeted test/review validates it on an identified build; otherwise it remains open, deferred with rationale, or accepted as residual risk by the responsible lead. Danish verifies INS-related fixes; Umer maintains the central register. Do not assert that all 18 inspection findings are closed before the audit.

## 9. Tools, techniques and methodologies

Git/GitHub and protected branches for change control; GitHub Actions `test` for automated checks; Python/FastAPI/SQLAlchemy/SQLite as implementation platform; pytest and pytest-cov for test/coverage evidence; Pylint and Radon for static analysis; black-box equivalence partitioning (EP) and boundary-value analysis (BVA); control-flow graphs and independent basis paths for white-box design; SQL transaction and event tracing for database correctness; timed load tests and five-user observation for validation; and cause/action verification in CAPA/GQM reporting. Tools and versions are taken from `requirements.txt` and the final execution report.

## 10. Media control

The project repository is the controlled source of implementation and quality records. Work starts from freshly updated `develop`; no direct commits to protected `main`/`develop`. Every PR includes its review and green required checks; shared changes receive additional review. The M2 baseline tag is `m2-baseline` (reported as `00cb1ce` in the M3 brief); M3 release is to be tagged `m3-final` **only after** the reviewed `develop -> main` merge. Report the actual final tag/hash and Actions run link; until then the tag is pending. Private `.claude-local/` artifacts never enter repository history.

## 11. Supplier control

Third-party Python packages are declared and pinned in `requirements.txt`. Before release, inspect versions, licensing and compatibility with the supported Python/OS environment; test a fresh install. The documented SQLAlchemy Windows binary-block workaround is an environment accommodation, not a substitute for the normal dependency checks. Do not silently upgrade dependencies during code freeze; dependency changes require tests, review and a recorded reason.

## 12. Records collection, maintenance and retention

Retain in Git/GitHub: commits, PRs, review comments, CI outcomes, test cases and actual outputs, coverage reports, Pylint/Radon outputs, defect/CAPA tables, inspection/audit records, GQM, risk revisions, RTM v1-v3, user pilot forms (without unnecessary personal data), final reports and the `m3-final` tag. Preserve release-specific evidence with commit hash, date, tool version and responsible owner. Keep records available through grading and course-completion requirements; no long-term retention promise is assumed.

## 13. Training

Every member should be able to explain their own code, test-first commit history, one before/after refactoring, pattern/SOLID rationale, a defect or failure scenario, and how the final figures were measured. Rehearse the end-to-end demo, including unauthorized access, double-booking rejection, pending approval, reschedule, notification and history. Conduct individual Q&A preparation and peer review of quantitative claims before submission.

## 14. Risk management

Hussnain maintains `docs/m3/risk-register-m3.md`, continuing risk IDs from M1/M2 (at least five fully assessed). For each risk record probability, impact, priority, owner, M1/M2/M3 status, mitigation, measured effectiveness, residual probability/impact and evidence. Priority examples: R1 concurrency/double-booking; R2 authorization/privacy; R3 inadequate tests; R4 database inconsistency on failure; R6 integration; R7 incomplete SQA evidence. New deadline and shared-file change risks may be added. Unresolved high risks require explicit escalation before tagging `m3-final`.

## 15. Glossary

| Term | Meaning |
|---|---|
| CAPA | Corrective and Preventive Action tracking of defects and process issues |
| CFG | Control Flow Graph, showing executable paths and decisions |
| CI | Continuous Integration: automated checks on repository changes |
| EP / BVA | Equivalence Partitioning / Boundary-Value Analysis |
| FR / QR | Functional Requirement / Quality Requirement |
| GQM | Goal-Question-Metric approach for evaluating process/product quality |
| IEEE 730 SQAP | Software Quality Assurance Plan organized using the 16 M1 outline sections |
| RTM | Requirements Traceability Matrix connecting requirements, code, tests, results and defects |
| V&V | Verification (conformance to specification) and Validation (fitness for user needs) |
| Booking conflict | A rejected operation violating occupancy/state rules; adjacent half-open intervals do not overlap |
| Baseline | Identified, reviewed project state referenced by a Git commit/tag |

## 16. SQAP change procedure and history

Changes are proposed on a feature/documentation branch, reviewed through a PR, checked against the RTM, requirements and code, and merged into `develop`. The SE431 lead controls SQAP revisions, with cross-checks from SE423 and artifact owners. If a requirement or metric changes, update dependent RTM, test, risk, CAPA and report sections consistently. The approved final revision must cite `m3-final` and the actual artifact hashes.

| Version | Date | Author | Change | Approval |
|---|---|---|---|---|
| M1 outline | Oct 2026 | CFBS team / Umer | Proposed 16-section quality plan and QR thresholds | M1 submission baseline |
| M2 V&V plan | 19 Nov 2026 | Umer | Execution-oriented verification/validation plan and provisional evidence | M2 artifact; historical status |
| 0.1 | 5 Dec 2026 | Umer | Consolidated 16-section M3 SQAP draft; explicit dependencies and evidence gates | Pending PR review |
| 1.0 | Pending | Umer, reviewed by team | Frozen-build measurements, verified defect dispositions, `m3-final` reference | Pending |

### Finalization checklist (not a seventeenth SQAP section)

- [ ] Replace draft baseline/test numbers with output from the frozen `develop` / `m3-final` revision.
- [ ] Link `docs/m3/test-execution-report.md`, `gqm.md`, `audit.md`, `risk-register-m3.md`, `rtm-v3.md`, `capa-log.md`.
- [ ] Verify FR-07 rescheduling is merged/tested before marking it complete.
- [ ] Reconcile INS-01..18, CAPA-01..16 and newly discovered issues with independent verification.
- [ ] Fill CI run identifiers, reviewers, release tag/commit and final sign-off.
- [ ] Align SE431 PDF and presentation to the same approved evidence.
