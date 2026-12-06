# CFBS Milestone 3 - Corrective and Preventive Action (CAPA) Log

**Prepared by:** Muhammad Umer, SE431 M3 lead  
**Status:** Final audited CAPA disposition -- 16/16 closed (6 December 2026)
**Previous baselines:** M1 risk/RTM, `docs/m2/capa-log.md`, Fagan inspection recorded in `m2-se431-report.tex`
**Final release:** `m3-final` -> `d4a2c96` (verified release tag)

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
| CAPA-05 | Missing final integrated coverage/concurrency evidence at the time of M2 drafting | Run final merged-build suite, coverage and concurrency checks; record actual results | Bilal / Hussnain | **Closed (M2 baseline `cc31ade`)**; final M3 coverage and concurrency evidence recorded after PR #48 | M2 SE431 report; `docs/m3/test-execution-report.md`; release CI |
| CAPA-06 | SA-04/SA-05: test Pylint findings | Configure lint rules and CI | Hussnain | **Closed**: PR #31 merged; independent audit verification | `docs/m3/audit.md` |
| CAPA-07 | SA-10: long test-file lines | Wrap remaining line without changing behavior | Bilal | **Closed**: line wrapped in `bad905e`, PR #48; zero C0301 violations, test Pylint 9.88 | Bilal execution report and Danish audit, PR #51 |
| CAPA-08 | R0903 suppressions require a reason on all four Strategy classes | Preserve base docstring and add explanations for StudentPolicy, FacultyPolicy, AdminPolicy | Umer | **Closed**: reasons in PR #44; public class docstrings restored in PR #45 (`3d7928b`), Pylint app 10.00 | Danish audit, PR #47; release PR #49 |

**Source note:** CAPA-01 to CAPA-08 reflect the M2 CAPA log and Hussnain's static-analysis report. Historical “open” statements in the M2 document are not automatically today's status; the evidence above distinguishes known merged changes from pending verification.

## 3. CAPA-09 and CAPA-10 carry-forward

CAPA-09 and CAPA-10 are historical M2 items. Their definitions are not present in
`docs/m2/capa-log.md`; preserve their identifiers and reconcile historical detail
with the M2 SE431 inspection record rather than assigning invented descriptions.
Danish's GQM baseline identifies CAPA-09 and CAPA-10 among the seven closed M2
items; the inspection's CAPA-11..16 grouping is independently documented below.

## 4. Fagan inspection follow-up: CAPA-11 to CAPA-16

The 22 November 2026 inspection identified 18 findings (6 Major, 12 Minor).
Danish's independent audit (`docs/m3/audit.md`) verifies **18/18 closed**,
with test, fix, review, and merge evidence for each INS ID. The following is the
exact grouping recorded in the audit, **not a one-to-one mapping**.

| CAPA | INS findings | Disposition | Authoritative evidence |
|---|---|---|---|
| CAPA-11 | INS-01 | Closed | Audit: past-slot approval regression, PR #28 |
| CAPA-12 | INS-02, INS-03 | Closed | Audit: post-commit SQL and publisher-failure fixes, PR #28 |
| CAPA-13 | INS-04, INS-05 | Closed | Audit: service authorization and schedule privacy, PR #28 |
| CAPA-14 | INS-06 | Closed | Audit: rollback/domain error handling, PR #28 |
| CAPA-15 | INS-11, INS-12, INS-13, INS-14 | Closed | Audit: real-database tests, mutation checks, approval race, PR #29/#35 |
| CAPA-16 | INS-07, INS-08, INS-09, INS-10, INS-15, INS-16, INS-17, INS-18 | Closed | Audit: state/time/reschedule/refactor checks, PR #29/#30 |

See `docs/m3/audit.md` for the individual defect descriptions, test-first commits,
fix commits, pre-fix failures, passing checks and moderator verification.
CAPA-07 and CAPA-08 were independently verified closed after PRs #48 and #45, respectively; see the final audit and GQM.
## 5. New findings discovered during M3

Assign the next available CAPA ID only after reconciling the authoritative CAPA-09 to CAPA-16 sequence; never reuse an existing ID.

| New ID | Source / test and date | Reproduction, expected versus actual | Severity | Owner | Fix commit | Verification and reviewer | Status |
|---|---|---|---|---|---|---|---|
| None identified | Final M3 release check | No new M3 findings beyond documented Issue #39 limitation | N/A | Team | N/A | Bilal test report and independent audit | No new CAPA opened |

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
| INS-to-CAPA mapping and closure evidence | Umer / Danish | `docs/m3/audit.md` | Verified for INS-01..18 |
| Booking Major/Minor fix commits and green CI | Hussnain | M3 inspection-fix PRs, tests, Actions | After merge |
| Test-lint and style fixes CAPA-06/07 | Hussnain, Danish, Bilal | PRs/CI and Pylint artifacts | After merge |
| Independent inspection re-verification | Danish | `docs/m3/audit.md` | After all fixes |
| Frozen-build tests, coverage and failures | Bilal | `docs/m3/test-execution-report.md` | After code freeze |
| Final RTM, SQAP and report reconciliation | Umer | `docs/m3/rtm-v3.md`, `docs/m3/sqap.md`, SE431 M3 report | Before submission |

## 8. References

- `docs/m2/capa-log.md` (M2 carry-forward record).
- `docs/m2/hussnain-static-analysis.md` (SA-01 to SA-11, CAPA-06 to CAPA-08).
- `docs/m3/rtm-v3.md`, `docs/m3/sqap.md`, `docs/m3/audit.md`, `docs/m3/test-execution-report.md`.
- `app/approvals/policies.py`; PR #26; commits `93e92e3`, `3e94cc4` (CAPA-08).




## Evidence Reconciliation - Final release (6 December 2026)

### Verified M2 and M3 corrective actions

| CAPA | Evidence | Current disposition |
|---|---|---|
| CAPA-01 | Local SQLAlchemy installation workaround; subsequent pytest runs successful | Resolved locally; portability validation remains separate |
| CAPA-02 | FR-06 Pylint corrections in `252f1d9`; Pylint 10.00/10 | Closed |
| CAPA-03 | FR-08 Approval API implemented and integrated; 207 local tests passed in M2 | Implementation gap resolved |
| CAPA-04 | PR #12 retargeted to `develop`; FR-06 changes subsequently integrated | Corrected |
| CAPA-05 | M2 closure at `cc31ade`; M3 tests/coverage/concurrency independently documented | Closed |
| CAPA-06 | Test lint merged in PR #31 and independently audited | Closed |
| CAPA-07 | `bad905e` / PR #48; verified zero C0301 findings; audit PR #51 | Closed |
| CAPA-08 | PR #44 reasons; PR #45 docstrings; Pylint 10.00; independently audited | Closed |

### Inspection follow-up

INS-01 through INS-18 are recorded and independently verified closed in `docs/m3/audit.md`.
The inspection recorded six Major and twelve Minor findings.

Formal closure requires:
- The corresponding corrective commit.
- A regression test or other reproducible verification.
- Evidence that the fix was merged into `develop`.
- Independent verification by Danish Ahmed where required.

The authoritative INS-to-CAPA mapping and 18/18 inspection closures are recorded in `docs/m3/audit.md`. Final independent GQM reports 16/16 CAPAs closed.
