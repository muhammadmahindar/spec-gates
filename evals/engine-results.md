# Small-change engine evaluation, 2026-12-21

**Decision: ready for supervised use on small, local, test-first changes.** This does not qualify the larger manual workflow, unattended production changes, or arbitrary repositories. The significant result is that the workflow can finish, not that every change will take less time than ordinary coding.

## End-to-end evidence

One frozen candidate (`dddd580a7e3e4c9f`, first 16 characters of the kit digest) ran three fully isolated builds with the same 40-minute and 40-launch cutoffs, `SIZE=S DECIDE=auto MAX_PARALLEL=2`, using the configured headless launcher. It reported Opus 5.5. The evaluator supplied the request and starter only. Each result below had an actual final review, matching snapshot, receipt hashes and ledger chain; `engine.py verify` was rerun on each frozen copy and returned `VERIFIED`, exit 0. No user answers were simulated in the live runs.

| Project | First failing red review | Final passing review | Builder elapsed | Launches | Private checks | Common mutants detected | Audit rows passed |
|---|---:|---:|---:|---:|---:|---:|---:|
| Python charge splitting | 6m06s | 10m17s | 10m41s | 17 | 8/8 | 5/5 | 16/16 |
| Go first repeat | 7m42s | 12m16s | 12m35s | 17 | 4/4 | 4/4 | 13/13 |
| TypeScript latest event | 8m41s | 14m24s | 14m53s | 19 | 4/4 | 4/4 | 19/19 |

All three submitted suites and original regression tests passed independently. The red snapshots reran as failing tests and the build snapshots as passing tests. The independent grader found no changes outside the allowed paths. The TypeScript run included one supplemental claim check and an audit retry: the first audit supplied an extra `R11_note` row. The engine kept that report and required the exact assigned set. CLI list-price estimates were $2.99, $3.03 and $4.00 respectively, not charges or a forecast.

Charge is a prior convergence case. It reached red at 22m45s and timed out without a closed record in the [earlier comparison](convergence.md). The Go and TypeScript tasks were new to this evaluation; the first Go run was also used to diagnose a contract bug before its clean rerun. These are small synthetic libraries, one successful attempt per listed project, not a statistical estimate or a comparison with a normal agent on the new tasks. The holdouts are now development cases.

## Failed attempts retained

- The initial prototype (`c21319fc84a1b04f`) stopped in build on charge and Go first-repeat. The prompt showed `claims` as a list while the parser required an object. Reviewers copied the list, producing `wrong claims set`. The corrected contract requests objects. An empty list is normalized only when no claims are expected. A missing or unexpected ID still blocks verification.
- The initial Go streaming attempt reached red in 20m53s and its code passed 4/4 private checks and detected 4/4 faults. It stopped without a verified record after a reviewer found a noncompiling mutant and the engine rejected the corrected mutation input because production files hadn't changed. The engine now recognizes a changed mutation file and runs fresh review and a re-check. This failure path was retested locally; no live streaming success is claimed.

## Post-trial hardening and limits

The frozen candidate recorded reviewer-added audit mutations in prose. The Python done reviewer independently replayed all three mentioned equivalents, but there was no uniform machine-readable requirement for these late discoveries. The current implementation requires explicit inventories in drift, audit and final receipts as well as build. New drift/audit survivors require an independent replay; a new unresolved discovery at final review blocks closure. It also preserves a valid worse row from an incomplete first audit, seals completed mutation inputs and requires a decision before adopting a pre-existing unreviewed profile. `verify` exits nonzero for partial or failed records.

These last safeguards were tested offline, not by silently changing the frozen live runs. I replayed the three live projects' saved designs, red and build files and mutation inputs on the hardened engine in new temporary repositories. The native checks and mutation runs were real; reviewers for these three replays were local doubles, not additional live verification. All three completed. Offline tests also exercise mixed-mode approvals, two dependent tasks, changed inputs, stale policy and baseline invalidation, rejected claims, interrupted or missing proof and final drift. Reuse of a clean baseline was exercised with local doubles, not timed as a live speedup.

Local checks passed: 298 shell checks, 40 engine/receipt/round tests and 35 evaluator tests, plus ShellCheck. A targeted C-locale check exposed `UnicodeDecodeError` in a test that read a UTF-8 brief as ASCII. Explicit UTF-8 decoding fixed it; the failed case, two-task approval flow and final drift check passed under that locale. No remote CI or deployment was run.

The engine does not authenticate a person behind an approval, prove semantic reviewer judgments, or isolate arbitrary code at the OS level. Use a trusted local checkout or a sandbox. The first-change rules gate and both default clean planning rounds remain mandatory. A change that needs exceptional handling can still stop. Do not accept a draft `done.md` or a successful builder exit as verification.
