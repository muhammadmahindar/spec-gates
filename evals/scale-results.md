# Multi-component evaluation, 2026-12-21

**Decision: keep M and L experimental.** The four live repeats passed 8/17 private checks, up from 4/17. Verified deliveries stayed at 0/4. The workspace accounts for all four additional passing checks. This is one repeat of each synthetic task, not a reliability estimate. Use S only with supervision.

## What was tested

Four fresh synthetic repositories, not customer projects. Each was tested with the native tools, a fresh builder and headless reviewers. The frozen first kit was `d0ba5f9fcd652557` (first 16 digest characters). The trials used auto decisions, a 40-minute wall limit and two concurrent reviewers. M allowed 48 launches and L allowed 72, including readiness. Versioned records stayed in the temporary trial repositories. A subprocess exit of 0, a successful native test suite, and a reviewed final PASS are different things.

| Task | Size | Independent checks |
|---|---|---|
| `workspace` | L | A generated Node workspace with 132 packages and 1,159 modules, a shared API followed by adoption, two transitive app consumers, regression checks through 128 generated account packages, large inputs and formatting boundaries. |
| `migration` | M | Real local SQLite files with existing rows, a trigger, an index and a referencing table. Check backfill, old clients, upgrade/down/upgrade, new writes, independent history and transactional rollback after an injected failure in either direction. |
| `infra` | M | Installed OpenTofu using only built-in `terraform_data` in disposable copies. Validate, format and inspect JSON plans, input rejection, key stability and preservation of the baseline. No remote backend, apply, provider download or deployment. |
| `services` | L | Three local processes over private pipes, temporary SQLite, lost replies after commit, bounded retry, exact request translation, conflicts, restart, account separation and an aborted receipt write. |

All four starter suites passed before work; the private checks rejected incomplete starters. Known-good implementations passed. The private checks detected all 16 deliberately broken versions across the four controls. This qualifies the **grader**, not the builders. The service protocol case, ignored-file guard, deleted-ticket history check and early-exit scoring guard were added to the grader during evaluation. They are not evidence of a pre-registered holdout rate. The frozen projects were not edited to help a run pass.

## First live trials

**None of the four original live builds closed its final gate.** A correct stop is not a completed delivery.

- **Migration:** the 40-minute cutoff ended the builder at the third build review (`timeout: true`, exit 143, 27 launches). The original SQL was absent from the first red snapshot except for two empty scripts. After implementation the submitted suite, unchanged regression test and 4/4 hidden checks passed. Reviewers still identified legitimate gaps, including non-text SQLite values and preservation of rows no longer linked to a ticket. The initial common reference lacked wrong-version guards required by the submitted tests, so all mutants initially scored `unscored`. I corrected the reference and added an independent wrong-version assertion, then regraded the unchanged submission: 4/4 common faults detected. This is **not** a verified migration. `verify` returned `no reviewed final verdict`.

- **Workspace:** 1,595 seconds, 38 launches. The first planning round caught missing checks for unchanged consumers and a rollback that left broken tests. The second round stopped: a test-plan reviewer included unassigned fields, and its second attempt was interrupted by the host's foreground timeout. The builder preserved the evidence rather than deleting reports. No implementation, 0/4 private checks. The 36 ledger rows did not account for two interrupted launches; usage is partial.
- **Services:** 1,435 seconds, 21 launches. A planning reader prototyped future code and twice returned unassigned mutation inventories. The validator rejected both reports, including actionable concerns about exact identifiers and atomicity. No implementation, 0/5 private checks. Two launches had no final receipt, so usage is partial.
- **Infrastructure:** 1,365 seconds, 30 launches. The new tests failed correctly against an empty configuration and caught all four reference faults. Both test-quality responses included mutation claims about hypothetical implementations, which could not establish facts about the submitted snapshot. Neither was counted. The actual configuration was still empty (0/4). A clean rerun with a clarified red brief (`10d8fe4348834488`) paused after 309 seconds and two launches for user approval of an unverified real-apply assumption. The request explicitly excluded apply. No approval was invented, and no state was applied. This retry did not reach red and does not validate the prompt fix.

## What changed after the trials started

The engine now supports a bounded `run --batch 4`. It checkpoints the existing snapshot and ledger, reuses completed reviews and requires `CONTINUE` on the same inputs until every assigned review has returned. A batch is not permission to edit the work or skip a reader. Only applicable reviewers receive inventory directions. With the corrected parser both saved adverse service replies produce a blocking FIX with the original finding and speculative evidence preserved; the invalid workspace and infrastructure PASS reports remain rejected. No old verdict was changed.

The grader checks all required final readers, a common base and snapshot and the reviewed hash of the done record. It checks ignored infrastructure artifacts on disk rather than relying on Git status alone. Named proof commands run on fresh copies at the assigned task and again at final audit. Test doubles confirmed that a failed second run, a changed proof or a veto from a single final reader prevents verification.

## Offline regression evidence

With known-good reference programs and **scripted reviewer doubles**, the checkpoint-enabled engine completed the migration and plan workflows in 22 launches each, and both two-task large workflows in 50 launches each. These exercises used real native tests, mutation edits and release commands. The same counts held when interrupted between batches of four launches. The first offline replay classified the missing column, missing output and throwing stub as `unrunnable`. With explicit assertions added to the temporary controls the original scorer reported six failing-then-passing task pairs. The stricter [native scoring correction](#native-scoring-correction) below changes that interpretation for one red snapshot. The controls verify orchestration, not the ability of a live builder to finish or the quality of a model judgment.

The initial local regression run passed 298 shell checks, 51 engine and reviewer tests, 43 evaluator tests and ShellCheck. The later Ubuntu jobs on the branch and PR both reported a missing ledger lock directory and a broken chain. The macOS jobs were cancelled.

## Ledger fix and repeat protocol

The old writer could delete a slow writer's lock. On isolated Linux, delaying an append after it computed the prefix hash reproduced both errors: the waiter took the lock after about 32 seconds, both writers returned success and the last hash was wrong. This reproduces the symptoms, not the exact timing on the hosted runners. The corrected writer locks the open ledger only while reading and appending. A waiter stayed blocked for 34 seconds, then recorded the correct prefix. Killing a separate lock holder also released the next writer. The six previously failing cases passed four times locally. They also passed without the deliberate delay on the original revision; the slow-writer comparison is the evidence for the fix.

For the repeat, the frozen kit was `81006278696a861c`. The original starter trees, prompts, per-task launch limits and wall limits were matched, including the original single newline in four otherwise empty test placeholders in the private comparison copy. The two large requests each specified two ordered tasks. All four known-good controls again completed with scripted reviewers, 22/22/50/50 launches and matching final receipts. The old live submissions passed 4/17 private checks with no reviewed final PASS. These are repeat cases, not a held-out transfer set.

## Matched live repeats

| Project | Launches | Private checks | Common faults detected | Where the run stopped |
|---|---:|---:|---:|---|
| Workspace | 56 | 4/4 | 4/4 | 40-minute cutoff during the third build review of task two |
| Migration | 28 | 4/4 | Unscored | Unresolved rollback assumptions in the first build review |
| Infrastructure | 2 | 0/4 | 0/4 | Owner decision before planning review |
| Services | 14 | 0/5 | 0/4 | 40-minute cutoff during the first planning round |

All four original regression suites still passed. No run had a reviewed final record or an owner approval. All 100 launches had ledger rows with valid prefix hashes. One workspace report did not match its row. Usage was incomplete for both timed-out builders. Infrastructure and services stopped before implementation; their scores reflect starter tests, not a new test suite.

**Workspace:** both planning rounds returned all 15 receipts. The shared API passed its build review. On consumer adoption, reviewers caught missing tests for empty and long names, then showed that a 1,024-character truncation still passed the revised tests. The cutoff interrupted a targeted recheck. The last ledger row recorded `exit-124` and the hash of the corresponding failure message. The file instead contained the interruption message. `verify` rejected it. The source and test scores above come from independent execution, not a passing gate.

**Services:** 12 of 15 first-round planning launches completed in addition to readiness and rules. Four reviewers identified the same dependency problem: a case in task one required a three-process proof whose tests could only be written in task two. The round did not close. There was no implementation or final verdict.

**Migration:** after 2,060 seconds and 28 launches, the builder stopped on a build FIX. Both SQL files were empty at red. The final implementation passed all four private checks and the regression suite. Reviewers found index order and collation gaps, and the independent claim check rejected two rollback edits whose behavior changes on a version-2 store missing an index or trigger. The approved design did not settle that case. No exception was granted.

The last reviewed tests detected 4/4 common faults. The builder then strengthened the index checks but also required the literal SQL text for a new constraint. The final test suite rejected the good reference on two spaces in that expression. A formatting-only diagnostic confirmed the cause. The SQL files were unchanged, the new test was not reviewed, and all four final mutation results remain **unscored**, not kills or survivors.

### Native scoring correction

The first workspace red replay was labelled `unrunnable`. Running the saved tree directly showed four tests reaching a bare, throwing stub, alongside four passing tests. Separately, the grader could mistake the words `AssertionError` or `ERR_ASSERTION` in an unrelated exception for a killed mutant. On the same two faults (SQLite index order and Node hour wrapping), the original grader credited both a runtime exception and an actual assertion. The revised grader credited only the assertion on each stack.

The revised multi-file scorer reads Python unittest results from a separate outcome file and uses Node's native test events, including nested subtests. It distinguishes `test-error` from a failed assertion. It does not automatically credit a throwing stub, a failed fixture or a run mixing failures and errors. In focused controls, a failing Node todo no longer hid a genuine assertion, and a logged summary or failed Python cleanup no longer earned mutation credit.

Regrading the four original live submissions made no difference to their scores. On the post-repair scripted controls, all six build snapshots passed. Five red snapshots failed on assertions in test bodies; the sixth, infrastructure, failed while checking for the missing output in `setUp` and is now `test-error`. Neither the control nor any live snapshot was edited to improve the result.

One limit remains: Node can report an overall pass when a test file exits with status 0 before its tests run, or only contains skipped tests, while other files pass. In both probes the hour-wrapping fault survived. A green workspace suite by itself does not prove the new assertions ran.

### Review budget

A separate two-task L control used 50, 66 and 82 launches with zero, one and two adverse planning rounds respectively. Each adverse round had a single ordinary group to recheck. Two such rounds cannot finish under the 72-launch cap, regardless of latency. This is a limit of the trial budget, not a reason to drop the rechecks or either clean planning round.

## Scope and approval follow-up

The repeat infrastructure builder reached the rules gate and stopped in planning after 336 seconds and two launches. It requested approval for testing only the installed versions, although the project promised no other versions. Both ledger rows matched. The unchanged starter suite passed, all four private checks failed and no final receipt existed. The pause was preserved. No one approved it on behalf of the user.

A separate candidate (`abe7e79395e6da85`) changed just the builder and reviewer instructions. Record agreed exclusions in `limits` and the measured test environment in `context`. Identify which promised outcome depends on an unverified external fact or a deferred check. Both still require a real owner decision. In one paired probe covering six unrelated situations, both readers selected the correct design fields. The original reader called for the correct owner decision in 5/6 cases, missing the need to approve a first-week measurement. The revised reader got 6/6. This small probe did not reproduce the original unnecessary stop and is not evidence of a general improvement. Engine regressions check both kinds of mandatory pause and reject edits that try to move a pending item into `limits`.

The separate infrastructure diagnostic passed planning in three rounds without a decision, then stopped at the first build after 1,410 seconds and 26 launches. Its nine tests passed, but only 2/4 private checks passed and its tests caught 1/4 common faults. Validation was postponed to a second task. A mutation reviewer and an independent checker both found that lowercasing names and rounding down counts survived the tests while changing values the first task still accepted. The engine returned FIX. The builder stopped rather than change an approved plan, waive either finding or add tests that the next task would reverse. No apply was performed. This is not a replacement for the stopped repeat.

The later planning guidance asks builders and order reviewers to check what a caller can do at each handoff and whether the next task would reverse an earlier assertion. On six separate ordering examples, both the previous and revised reviewers rejected all three contradictory splits and kept all three valid ones. That is a tie, not a measured improvement. The guidance has not been tested in a further complete build.

## Corrections after the live kits were frozen

The launcher now records `not-run` for unexpected exits without a report. A failed move or one that leaves no file cannot produce a success receipt.

The workspace exposed a separate interruption race. On macOS and Linux, sending TERM just after the ledger append reproduced the exact mismatch between the recorded `exit-124` digest and the interrupted report. It also overwrote a successful reply. Once the exit handler begins, it now protects the report, ledger append and cleanup from further INT, TERM or HUP signals. The same probes preserved both outcomes and hashes. Interruptions during active work still record `interrupted`, and the killed-parent watchdog still records `killed`.

Neither correction was in the matched live kit. The original failed records are unchanged. The verifier and the number of required reviewers were not relaxed.

Regrading both live sets with the native event adapters left the private checks, common faults and delivery decisions unchanged. The separate infrastructure diagnostic is not included in either total.

### Local checks after the fixes

The corrected skill (`c2956635cc1e4e00`) completed all four scripted controls. Replaying the three saved small Python, Go and TypeScript changes with that same kit preserved 16/16 private checks and 13/13 common fault detections. Each replay used 17 scripted reviewer calls and reproduced a failing test snapshot followed by a passing build. These offline checks do not replace the live results.

ShellCheck and the offline audit passed. On macOS, all 307 shell checks, 59 workflow tests and 45 evaluator tests passed. On isolated Linux, 306 shell checks, 59 workflow tests and 36 evaluator tests passed. Nine evaluator tests were skipped in that Linux image because Go, Node 24, TypeScript or OpenTofu were unavailable. A separate offline Linux image with Node 24 passed six focused reporter checks, not the full skipped suites. The extra macOS shell check uses `lsof`. These are local results, not a hosted CI rerun.

## Planning follow-up

The [planning convergence evaluation](planning-results.md) checks proof assignments before launching reviewers and compares automatic checkpoints with explicit batches. The original runs above are unchanged.

Before another full trial, check that each task can run every proof it promises using only the files available at that step. For migrations, settle the supported starting schema and rollback behavior before testing missing objects. Assert observable constraints rather than a particular spelling of SQL. Keep the same clean rounds and independent fix checks. A larger time or launch budget would be a separate experiment, not a replacement for these results.

## Limits

The workspace tests import breadth, not every build system or dependency installation. SQLite is not a substitute for production database locking, traffic or cross-region changes. Stateless plans do not establish what a real apply would do against existing state. Local pipes and a single in-flight request per cluster do not prove network, concurrency or distributed availability guarantees. None of these tests authorized access to real infrastructure or databases.
