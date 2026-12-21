# Planning convergence, 2026-12-21

**Keep M and L experimental.** Checkpoints reduced handoffs and the service run reached an owner decision sooner, but neither live plan was approved. Across the two repeated projects, private checks fell from 4/9 to 0/9 because neither builder reached implementation. All 52 new launches had matching ledger rows and report hashes. The next priority is first-round plan quality, not a larger budget.

## What changed

The [prior service run](scale-results.md#matched-live-repeats) spent 40 minutes without finishing its first planning round. Two issues were measurable: a test case required proofs unavailable to its first task, and two gaps between reviewer batches lasted 480 and 449 seconds. The timestamps do not identify why the caller took that long.

- **Before any planning launches:** a case can declare `proofs`. Every task using it must supply all of them. In projects with named checks, a case shared by tasks with no common check must be clarified, split or moved. An explicit empty list is for a case proved by the full suite alone. It cannot exempt a task from its own proof requirements. Projects without named checks can still share cases.
- **During M/L planning:** plain `run` saves intermediate checkpoints and continues within the command. `--batch N` still returns control after at most N fresh launches. A checkpoint is not a pass. `FIX`, `STOP` and `APPROVAL` still return control to the caller.

This is a structural check, not an interpretation of arbitrary test descriptions. A common name alone cannot prove that a command works with the files or interfaces available at that step. The coverage reviewer still checks the actual plan, including cases marked full-suite-only.

## Controlled comparison

The local baseline was `c2956635cc1e4e00`; the frozen candidate was `fe728cc7f6060bcc` (first 16 characters of the skill digest). Four saved designs passed the original preflight. The candidate rejected the ambiguous service case before generating planning files or launching a reader, and accepted the workspace, migration and infrastructure designs unchanged. The infrastructure case shared a proof across tasks.

An exhaustive small check used one case, one to three tasks and three possible proof names. Each task had any nonempty subset of the names. The case declaration was absent or one of the eight subsets, including the empty set. In all 3,591 combinations, the candidate admitted the 909 valid assignments, rejected the 2,496 with an explicitly unavailable dependency and requested clarification for 186 undeclared cases without a common proof. The original engine did not interpret case proof declarations. These are validation checks, not 3,591 live projects.

The table counts **calls to `run` / new reviewer launches during planning only**. Native baselines ran in disposable projects. Reviewers were scripted. All arms used two workers and the same two clean rounds, and ended at `RED`, not final verification.

| Scenario | Original `--batch 4` | Original plain | Candidate `--batch 4` | Candidate plain |
|---|---:|---:|---:|---:|
| Node workspace, clean design | 8 / 30 | 1 / 30 | 8 / 30 | 1 / 30 |
| Three services, conflicting proof assignments | 13 / 49 | 2 / 49 | 9 / 30 | 2 / 30 |
| New Go queue, one unrelated scope finding | 6 / 19 | 2 / 19 | 6 / 19 | 2 / 19 |

Plain `run` already avoided caller turns. The difference is that it now also saved six intermediate planning checkpoints on each large control and three on the Go control. Explicitly batched calls remained bounded. On the service control, four scripted readers objected to the old design; the new preflight stopped that input with zero launches. The same correction moved the combined check to the task able to run both proofs. The 19-launch difference is one avoided invalid round plus four rechecks, **not** a general discount on reviews. The Go finding still required a full new round and its targeted recheck.

The first comparison script incorrectly required two consecutive clean rounds to have identical raw Git tree IDs. The only differences were intervening review files and status. The corrected comparison verified the exact snapshot and base for each round, the intact ledger, and unchanged reviewer-visible files between clean rounds. No engine check was loosened.

The regression tests interrupt planning immediately after a saved checkpoint, reject a changed spec before another launch, then resume the restored input without repeating a reader. They also exercise a mixed-mode owner pause, an ordinary fix and targeted recheck, and a stopped design. Five deliberately faulty copies failed on assertions: dropping the exemption for projects without named proofs, ignoring a misspelled case key, taking the union rather than the intersection of task proofs, skipping case requirements, and hard-coding the checkpoint size. Each clean and restored control passed.

## Live follow-up

The large trials used fresh builders and independent reviewers on the prior starter trees and requests, with the same two workers, 72-launch cap, 40-minute deadline and no owner answers. These are historical comparisons on repeated fixtures, not randomized trials or new holdouts. The preceding live run used `81006278696a861c`, not the offline comparison baseline.

**Services:** the new run returned all 15 first-round receipts in a 500-second review window. The three checkpoint gaps without an active reviewer were 1, 2 and 4 seconds. The previous run returned only 12 in a 1,290-second window before timing out. This is progress to a decision, not approval of the plan. The new round had 4 PASS, 8 FIX and 3 STOP verdicts. Reviewers found a proposed test that bypassed the required harness, an unspecified balance overflow policy, and a replay case that could confuse a credit amount with the running balance. The builder stopped after 897 seconds and 17 total launches. No implementation was submitted; 0/5 private checks passed. The builder also reported inspecting the supplied launcher, a trial-boundary deviation. The observer and request hashes still matched.

**Workspace:** planning started 1,195 seconds into the trial. The rules gate had already required a fix: a command sequence discarded a failed test-count check and could report success with zero matching tests. The first planning round took 600 seconds, versus 406 seconds previously. Both returned 15 receipts, but the previous round was clean and the new one had seven groups requesting fixes. Reviewers identified a scope check that missed untracked files, rollback instructions that left incompatible tests behind, and a consumer check that could pass without exercising its target.

The 40-minute deadline ended round two during a targeted recheck (`timeout: true`, builder exit 143, last reviewer `exit-124`). All 35 launches had ledger entries and matching report hashes, including the failure. This time the run never reached implementation: 0/4 private checks passed, down from 4/4 in the previous workspace trial. The unmodified starter suite passed and detected none of the four common faults. Usage was incomplete. Neither large run had a reviewed final verdict.

The time limit ended the run, not the launch cap. But by the end of the **first** planning round, the two-task workspace plan could no longer finish under the cap either. It had used 19 launches. Two clean planning rounds needed another 30, and the seven affected groups needed eight more launches for targeted rechecks, including one paraphrase check. Red, build, drift, audit and final review required at least 18 more. That is a lower bound of **75 launches against a limit of 72**, not a count of live calls made. A separate scripted control reproduced the 75-launch path, with 15, 23 and 15 planning launches in its three rounds. The live limit was not raised and no recheck was waived.

## Changes after the live kit was frozen

The stopped service builder edited its design after review. The original reviewed snapshot and the terminal stop were preserved. The follow-up engine now rejects a changed stopped design rather than silently displaying the earlier stop against it. Ordinary `FIX` rounds remain editable. The audit and final record now list all distinct task owners for shared requirements. These repairs and restored background guidance for long post-planning commands were not substituted into the live trials.

The revised kit (`51d0ca8cdc315cd1`) completed all four offline controls using automatic planning and bounded calls after planning. The migration and plan-only infrastructure controls each used 22 launches; the workspace and services controls each used 50. All six build snapshots passed, and all four final records had matching receipts. Five red snapshots failed on assertions; the infrastructure red remained `test-error` because the assertion ran in setup. Three saved small Python, Go and TypeScript replays retained 16/16 private checks and 13/13 common fault detections. All seven used scripted reviewers, not new live judgments.

Local regression checks passed: 307 shell checks, 71 workflow tests and 45 evaluator tests on macOS. Isolated Linux passed 306 shell checks, 71 workflow tests and 36 evaluator tests; nine additional evaluator tests were skipped because their native toolchains were unavailable. ShellCheck and the offline audit passed. These are not hosted CI results.
