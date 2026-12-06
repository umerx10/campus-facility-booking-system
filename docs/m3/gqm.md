# GQM measurement program (M3)

Owner: Danish Ahmed. Method: Goal-Question-Metric (Basili). Every value below comes from tool output
or a repository file at the commit named; the commands are listed in section 4 so each number can be
reproduced.

## 1. Goal

| Facet | Value |
|---|---|
| Object | The CFBS verification process: Fagan inspection, static analysis (Pylint, Radon), automated tests (pytest, pytest-cov) and CI |
| Purpose | Evaluate |
| Quality focus | Effectiveness at finding and correcting defects in the booking rules (FR-04, FR-05, FR-07, FR-08) |
| Viewpoint | The QA team |
| Context | The M2 build under assurance (`cc31ade`; code unchanged up to `d5e3cd5`) and the final M3 build (`develop` at `f94d17d`, 6 Dec 2026, after the code freeze) |

## 2. Questions and metrics

### Q1. Which verification activities find the defects that matter?

| Metric | Definition | M2 baseline | M3 final |
|---|---|---|---|
| M1.1 Defects per activity, by severity | Findings recorded by each activity on production code | Fagan inspection: 18 (6 Major, 12 Minor) on 301 lines of `app/bookings`; Pylint on `app`: 3 findings, all Low, all fixed (SA-01..03); CI: 1 Major test defect (CAPA-10, runs 30-40 red) | Moderator audit (`docs/m3/audit.md`): 1 corrective action not effective (CAPA-08, O4) and 1 new test-lint false positive (O3); Pylint on `app`: 0 findings (10.00); failure injection: 0 new defects (M1.3) |
| M1.2 Inspection defect density | Defects / KLOC of inspected code | 59.8 per KLOC; 19.9 Major per KLOC | not repeated (no re-inspection in M3) |
| M1.3 Defects found by failure injection | Defects revealed by the injected-failure tests | not run | notifications: 0 (both scenarios handled, `707a0bc`); bookings: 0 new (the locked-database test `7bb1691` reproduced INS-06, already found by the inspection, and passes after `60ef419`) |

### Q2. How well do the automated tests protect the booking rules?

| Metric | Definition | M2 baseline | M3 final |
|---|---|---|---|
| M2.1 Statement coverage | `pytest --cov=app --cov-branch`, statements covered / total | 97.9% (1025 / 1047) | 98.2% (1135 / 1156) |
| M2.2 Branch coverage | Branches covered / total | 85.9% (79 / 92) | 88.7% (94 / 106) |
| M2.3 Overlap-boundary mutants killed | Change `<` to `<=` on each side of the overlap predicate in `BookingRepository.find_confirmed_overlaps`; a mutant is killed when at least one test fails | 0 of 2 (both mutants: 207 passed) | 2 of 2 (each mutant: 2 failed, 289 passed; killed by the INS-11 touching tests and the INS-14 midnight tests) |
| M2.4 Automated tests | Tests collected and passed | 207 passed | 291 passed |

### Q3. How quickly and how completely are defects corrected?

| Metric | Definition | M2 baseline | M3 final |
|---|---|---|---|
| M3.1 CAPA closure rate | Closed CAPA items / all CAPA items | 7 of 16 closed (CAPA-01..05, 09, 10) | 14 of 16 closed (CAPA-06 and CAPA-11..16 added); open: CAPA-07 (one line), CAPA-08 (three suppressions) |
| M3.2 Time to fix inspection Majors | Days from the inspection (22 Nov 2026) to the merged fix of INS-01..06 | open | 13 days (all six fixed in PR #28, merged 5 Dec 2026) |
| M3.3 Test-first fixes | Inspection fixes whose failing test was committed before the fix / all inspection fixes | n/a | 10 of 10 behaviour fixes (INS-01..07, 09, 10, 15); the other 8 items were test gaps (INS-11..14) or refactoring (INS-08, 16..18) |

## 3. Interpretation

M2 baseline: statement coverage was 97.9%, yet both overlap-boundary mutants survived the whole suite
and the inspection found 6 Major defects in code the tests almost fully covered
(`app/bookings/service.py` 100% and `repository.py` 92% of statements). Coverage alone overstated how well the tests protected the booking rules: the tests
ran the code but did not check its boundaries on the real database. Static analysis found only
low-severity findings in production code, so for the booking rules the inspection was the most
effective activity in M2.

M3 final: coverage rose only slightly (statements 97.9% to 98.2%, branches 85.9% to 88.7%), but the
boundary mutants went from 0 of 2 to 2 of 2 killed. The tests that kill them are the INS-11 and
INS-14 boundary tests on the real database, which the inspection asked for. So the gain in test
effectiveness came from the inspection's findings, not from more coverage, and mutation results are
a better measure of how well the booking rules are protected than coverage. Correction was complete
for the inspection (18 of 18 closed in 13 days, every behaviour fix test-first) but weaker for the
small static-analysis items: CAPA-07 and CAPA-08 stayed open, and for CAPA-08 the audit found a
commit whose message claimed a change its diff did not make. Answer to the goal: the inspection was
the most effective activity at finding defects in the booking rules, the test-first fixes made the
corrections verifiable, and the moderator audit was needed to catch a correction that only looked
done.

## 4. Data collection

| Metric | Source and command |
|---|---|
| M1.1, M1.2 | Fagan defect log and metrics (SE431 M2 report, section 2); `docs/m2/hussnain-static-analysis.md`; CAPA log |
| M1.3 | `python -m pytest tests/notifications/test_failure_injection.py -v` |
| M2.1, M2.2, M2.4 | `python -m pytest --cov=app --cov-branch --cov-report=term`, then `python -m coverage json` for the totals |
| M2.3 | Edit one comparison in `app/bookings/repository.py`, run `python -m pytest -q`, restore with `git checkout -- app/bookings/repository.py`; once per side |
| M3.1 | CAPA log (M2 report; `docs/m3/capa-log.md` at M3) |
| M3.2, M3.3 | `git log --format="%h %ad %s" --date=short` on the merged `fix: INS-..` and `test:` commits |
