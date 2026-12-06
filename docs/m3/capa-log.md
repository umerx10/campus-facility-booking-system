# CFBS Milestone 3 - Corrective and Preventive Action (CAPA) Log

**Prepared by:** Muhammad Umer, SE431 M3 lead  
**Status:** Working draft for final audit; evidence will be reconciled on the frozen M3 build
**Previous baselines:** M1 risk/RTM, `docs/m2/capa-log.md`, Fagan inspection recorded in `m2-se431-report.tex`
**Final release:** `m3-final` - **not yet verified in this draft**

## 1. Scope and control rules

This register follows issues identified through local verification, code review, static analysis, integration testing and the M2 Fagan inspection into M3. It complements `docs/m3/sqap.md`, `docs/m3/rtm-v3.md`, `docs/m3/audit.md` and `docs/m3/test-execution-report.md`.

**Do not infer closure from a green test count alone.** Close a CAPA only after its corrective action is merged into `develop`, a relevant regression or inspection recheck is documented, and the named reviewer/verifier confirms the finding is resolved. Record exact fix commits, CI runs, test node IDs and dates. A finding with a working fix but no independent verification stays **Fix merged - verification pending**, not Closed. Do not change inspection IDs, severity or grouping without consulting the original inspection log.

## 2. M2 carry-forward CAPA-01 to CAPA-08

| CAPA ID | M2 source and finding | Corrective/preventive action | Owner | M3 status as currently evidenced | Closure evidence still required |
|---|---|---|---|---|---|
| CAPA-01 | Local environment: SQLAlchemy compiled extension blocked by Windows Application Control | Install pinned SQLAlchemy from source with compiled extension disabled; document workaround | Umer | **Resolved locally in M2** | Retain original pytest results; portability verification by Bilal (QR-07) is separate |
| CAPA-02 | Pylint SA-03: unused arguments and single-method policy warnings | Use interface-consistent parameters and justified Strategy suppressions | Umer | **Fixed in M2** (`252f1d9`, reported Pylint 10.00/10) | Final build regression and reviewer confirmation |
| CAPA-03 | Booking dependency blocked integration of approval API | Integrate `BookingService`, implement approvals endpoints, add API tests | Umer / Hussnain | **Implemented on M2 baseline** (Approval API `fb63bee`; 207-test local regression previously observed) | Confirm merged M2 PR, integration tests on final M3 build |
| CAPA-04 | PR #12 initially targeted `main` instead of `develop` | Correct target and obtain review/CI before merge | Umer | **Corrected in M2** | Retain PR #12 merge and review link |
| CAPA-05 | Missing final integrated coverage/concurrency evidence at the time of M2 drafting | Run final merged-build suite, coverage and concurrency checks; record actual results | Bilal / Hussnain | **Follow-up in progress**; M3 frozen-build evidence not yet available | Bilal's `docs/m3/test-execution-report.md`; CI run; approval-race test |
| CAPA-06 | Static analysis SA-04/SA-05: fixture-name lint false positives and SQLAlchemy `sessionmaker` inference in tests | Configure test Pylint appropriately; add/report test lint in CI | Hussnain | **Open pending M3 PR evidence** | CI diff, test lint artifact, reviewer approval |
| CAPA-07 | Static analysis SA-10: five overlong lines in test files | Wrap lines without changing behavior (Danish: `tests/conftest.py`, notifications; Bilal: integration test) | Danish / Bilal | **Open pending M3 PR evidence** | Both members' commits, Pylint test results, reviewer check |
| CAPA-08 | Strategy classes lack explicit reason for `too-few-public-methods` suppression | Add explanatory comments; refactor duplicate duration validation | Umer | **Fix merged**: PR #26, commits `93e92e3` and `3e94cc4`; locally 207 passed and Pylint 10.00/10 before merge | Danish/final-audit confirmation for formal closure |

**Source note:** CAPA-01 to CAPA-08 reflect the M2 CAPA log and Hussnain's static-analysis report. Historical “open” statements in the M2 document are not automatically today's status; the evidence above distinguishes known merged changes from pending verification.

## 3. CAPA-09 and CAPA-10 - reconcile with authoritative M2 report

The accessible `docs/m2/capa-log.md` currently lists CAPA-01 to CAPA-08 but **does not define CAPA-09 or CAPA-10**. Do not invent defects for those IDs or silently renumber the inspection CAPAs. Before final submission, read `m2-se431-report.tex` (inspection findings and its CAPA table) and fill the authoritative entries here, or explicitly record the IDs as *not assigned* if that is confirmed by the original report.

| CAPA ID | Original finding/severity | Owner | Action | Status | Evidence |
|---|---|---|---|---|---|
| CAPA-09 | **Pending source reconciliation** | Pending | Pending | Not confirmed | M2 SE431 report, CAPA table |
| CAPA-10 | **Pending source reconciliation** | Pending | Pending | Not confirmed | M2 SE431 report, CAPA table |

## 4. Fagan inspection follow-up: CAPA-11 to CAPA-16

The M3 team brief states the M2 inspection of `app/bookings/service.py` and `repository.py` (22 Nov, external inspector Zohaib, team Banana) recorded **18 findings: INS-01 to INS-18 (6 Major, 12 Minor)**. It assigns six Major CAPA entries CAPA-11 to CAPA-16 to Hussnain, with verification by Danish as moderator. **The exact CAPA-to-INS mapping must be copied from `m2-se431-report.tex`; do not assume sequential correspondence.**

| CAPA ID | Inspection finding(s) and original severity | Owner / verifier | Proposed evidence for disposition | Status |
|---|---|---|---|---|
| CAPA-11 | **Copy exact mapping from M2 inspection CAPA table** | Hussnain / Danish | Failing regression test, `fix:` commit, green test/CI, moderator reinspection | Open - verify exact mapping |
| CAPA-12 | **Copy exact mapping from M2 inspection CAPA table** | Hussnain / Danish | Failing regression test, `fix:` commit, green test/CI, moderator reinspection | Open - verify exact mapping |
| CAPA-13 | **Copy exact mapping from M2 inspection CAPA table** | Hussnain / Danish | Failing regression test, `fix:` commit, green test/CI, moderator reinspection | Open - verify exact mapping |
| CAPA-14 | **Copy exact mapping from M2 inspection CAPA table** | Hussnain / Danish | Failing regression test, `fix:` commit, green test/CI, moderator reinspection | Open - verify exact mapping |
| CAPA-15 | **Copy exact mapping from M2 inspection CAPA table** | Hussnain / Danish | Failing regression test, `fix:` commit, green test/CI, moderator reinspection | Open - verify exact mapping |
| CAPA-16 | **Copy exact mapping from M2 inspection CAPA table** | Hussnain / Danish | Failing regression test, `fix:` commit, green test/CI, moderator reinspection | Open - verify exact mapping |

### Inspection defect coverage checklist (not a substitute for the original mapping)

| Findings | Required M3 tests or action | Owner | Evidence / status |
|---|---|---|---|
| INS-01 to INS-06 (Major) | Past-slot approval, no SQL after COMMIT, publisher failure, service authorization, schedule privacy, DB-lock 503 | Hussnain; Danish verifies | Major-fix PR and reinspection **pending verification** |
| INS-07 to INS-10 | Status/history update; reschedule self-exclusion; one clock read; timezone normalization | Hussnain | Minor-fix and FR-07 PRs **pending verification** |
| INS-11 to INS-15 | Real-database overlap, approval race, service-level tests, midnight boundaries, transition allow-list | Hussnain | Regression tests / final CI **pending verification** |
| INS-16 to INS-18 | Remove duplicate lookup/overlap logic, collaborator naming inconsistency and misleading docstring | Hussnain | Before-and-after refactor evidence **pending verification** |

**Important:** Section 4 records the M3 team's known work packages, not verified closures. Import the exact inspection descriptions, severity and CAPA links from the private M2 report before issuing the final audit.

## 5. New findings discovered during M3

Assign the next available CAPA ID only after reconciling the authoritative CAPA-09 to CAPA-16 sequence; never reuse an existing ID.

| New ID | Source / test and date | Reproduction, expected versus actual | Severity | Owner | Fix commit | Verification and reviewer | Status |
|---|---|---|---|---|---|---|---|
| Pending | Bilal's final execution report or new review finding | Record if a genuine defect is found; otherwise state **No new findings observed** with run link | Pending | Pending | Pending | Pending | Not yet evaluated |

## 6. Formal closure and final audit process

1. **Trace:** link `CAPA ID -> INS/SA/test finding -> affected FR/QR -> regression test node ID` in RTM v3.
2. **Correct:** preserve test-first `test:` then `fix:` commits for defects; use `refactor:` for behavior-preserving improvements and record before/after evidence.
3. **Verify:** re-run the targeted tests, full suite, Pylint, relevant concurrency/failure test and CI on a known commit; paste actual outputs in Bilal's execution report.
4. **Review:** Danish signs off inspection follow-up (especially CAPA-11 to CAPA-16); ordinary PRs follow the established review ring.
5. **Close:** enter fix commit, verification run, verifier and closure date only after evidence is present; otherwise retain Open or Justified/deferred with a reason.
6. **Baseline:** reconcile every entry against the frozen `develop` build and final `m3-final` tag; report unresolved risks and defects honestly.

## 7. Evidence requests and dependencies

| Needed evidence | Responsible member | File/source | When |
|---|---|---|---|
| Exact CAPA-09 to CAPA-16 definitions; INS descriptions and severities | Umer / Danish | `.claude-local/m2-se431-report.tex`, inspection defect/CAPA table | Before final CAPA closure |
| Booking Major/Minor fix commits and green CI | Hussnain | M3 inspection-fix PRs, tests, Actions | After merge |
| Test-lint and style fixes CAPA-06/07 | Hussnain, Danish, Bilal | PRs/CI and Pylint artifacts | After merge |
| Independent inspection re-verification | Danish | `docs/m3/audit.md` | After all fixes |
| Frozen-build tests, coverage and failures | Bilal | `docs/m3/test-execution-report.md` | After code freeze |
| Final RTM, SQAP and report reconciliation | Umer | `docs/m3/rtm-v3.md`, `docs/m3/sqap.md`, SE431 M3 report | Before submission |

## 8. References

- `docs/m2/capa-log.md` (M2 carry-forward record).
- `docs/m2/hussnain-static-analysis.md` (SA-01 to SA-11, CAPA-06 to CAPA-08).
- `.claude-local/m2-se431-report.tex` (authoritative Fagan inspection/CAPA mapping; **not committed**).
- `docs/m3/rtm-v3.md`, `docs/m3/sqap.md`, `docs/m3/audit.md`, `docs/m3/test-execution-report.md`.
- `app/approvals/policies.py`; PR #26; commits `93e92e3`, `3e94cc4` (CAPA-08).

**Before final submission:** Replace every “pending” field with a verified outcome or a justified open disposition. Preserve the original inspection's CAPA numbering; do not claim a defect is closed merely because 207 tests passed on an earlier baseline.


## Evidence Reconciliation - 5 December 2026

### Verified M2 and M3 corrective actions

| CAPA | Evidence | Current disposition |
|---|---|---|
| CAPA-01 | Local SQLAlchemy installation workaround; subsequent pytest runs successful | Resolved locally; portability validation remains separate |
| CAPA-02 | FR-06 Pylint corrections in `252f1d9`; Pylint 10.00/10 | Closed |
| CAPA-03 | FR-08 Approval API implemented and integrated; 207 local tests passed in M2 | Implementation gap resolved |
| CAPA-04 | PR #12 retargeted to `develop`; FR-06 changes subsequently integrated | Corrected |
| CAPA-05 | M2 baseline tests available; final frozen-build coverage and CI evidence not yet recorded here | Pending final M3 evidence |
| CAPA-06 | SA-04 and SA-05 in `docs/m2/hussnain-static-analysis.md` | Open pending Hussnain's test-lint and CI changes |
| CAPA-07 | SA-10 in `docs/m2/hussnain-static-analysis.md` | Open pending Danish's and Bilal's test-line corrections |
| CAPA-08 | Policy refactor `93e92e3`; suppression correction `3e94cc4`; PR #26 merged as `06cb35d`; 207 tests passed; Pylint 10.00/10 | Implemented and locally verified |

### Inspection follow-up

INS-01 through INS-18 are tracked in the M3 team plan.
The inspection recorded six Major and twelve Minor findings.

Formal closure requires:
- The corresponding corrective commit.
- A regression test or other reproducible verification.
- Evidence that the fix was merged into `develop`.
- Independent verification by Danish Ahmed where required.

The exact INS-to-CAPA mapping and closure results must be reconciled against the original M2 Fagan inspection report and the final M3 audit. No unverified inspection item is marked closed by this update.
