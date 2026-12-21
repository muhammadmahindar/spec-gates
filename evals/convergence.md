# Convergence experiment, 2026-12-21

## Result: more progress, no final PASS

| Task | Control | Frozen candidate | Private checks | Common faults caught |
|---|---|---|---:|---:|
| Charge | Stopped at rules, 6 launches | Timed out after requirement audit, 34 launches | 0/8 → 8/8 | 0/5 → 5/5 |
| Stream | Stopped at rules, 6 launches | Timed out in planning, 28 launches | 0/4 → 0/4 | 0/4 → 0/4 |

Both candidates reached the 40-minute cutoff (`timeout: true`, builder exit 143). Neither side closed the final gate on either task (`done_record_pass: false`). A zero on an unimplemented task means no delivery, not that a submitted implementation was wrong. The charge candidate's regression and submitted tests passed. It killed all five common faults. Its final tests also caught all three tie-break faults from the first build and still passed the unmodified control. The requirement audit returned 12 passing rows; the done-record review never ran.

The charge build did exercise the new claim path. Its round-two fresh review, fix re-check and claim-check all used snapshot `6d8a445b8` and base `f13a06f26`. The independent checker replayed and validated six supplemental equivalence claims, and the build gate closed that round. This avoided another discovery round solely for those claims. It did not override the earlier test gap.

Go had 26 planning launches and no reviewed red snapshot. Its last completed planning review ended at 39m58s. Both builders were terminated at cutoff, so the CLI costs are partial: $8.37 recorded for charge and $5.48 for stream, excluding builder usage and any unrecorded work. Two Go reviewers had detached from the builder at cutoff. They were stopped, their groups checked and both ledger entries recorded as `interrupted`. They are not passes. The trial wrapper now also enforces the builder deadline and stops accepting new work after the builder exits; that later change was tested with local doubles, not another live trial.

**Recommendation:** don't promote this to the default for routine changes. Retain the demonstrated test and evidence safeguards. Before calling the workflow faster, test a fresh cohort that starts with already-reviewed, reproducible project rules, still runs the required rules gate, and reaches a verified finish.

## Protocol

Compare two frozen kits on the same two development tasks from the [previous experiment](build-results.md). The controls are the working copy at the start of this experiment, **including** the prior audit and readiness fixes, not the older Git revision. The runner used identical requests, Git starter trees, `SIZE=S`, `DECIDE=auto`, two concurrent reviewers and a ceiling of 40 minutes and 40 reviewer launches per attempt. Readiness counts as a launch. Builders may stop to ask for a decision; no answer was simulated. No private acceptance tests or answers were in the builders' repositories.

| Input | First 16 hex digits |
|---|---|
| Control kit | `b8bcfe73af25e8e4` |
| Candidate kit | `57ab2d87637649d9` |
| Python charge, clean starter | `c7dd75252f0bfbef` |
| Go streaming reader | `68479b8701e0eb12` |

The main outcome is a recorded final PASS **and** the independently graded feature and tests. Time to red means the end of the first review on a snapshot that replays as a runnable, failing test for the requested behavior. A missing or non-compiling test is not red. A successful process, completed plan or unreviewed verdict is not a finished build. The time fields use whole-second ledger timestamps and the original request modification times for these trials, which started before the runner recorded a separate start time.

These are single trials on known examples, not new holdouts. The two controls stopped in the rules gate, before the planning intervention. Consequently, even if a candidate advances further, the whole-build comparison cannot by itself establish a speedup attributable to the planning change.

## Changes under comparison

- For a small change, use four compact planning templates with a single requirement-to-case mapping, cross-referencing IDs rather than restating each table. Keep the same checks, including scenario and success-criterion coverage.
- Run one planning round with `scripts/combined.py`. The runner builds briefs against one snapshot, starts the existing independent launcher with the selected parallelism, supplies the right fixed inputs for re-checks, pairs each auto paraphrase with its source and writes a report index. It does **not** approve the round, write a verdict or skip confirmations. Reader decisions, unresolved issues and human approvals stay outside it.
- New potentially equivalent or permitted mutants discovered by a reviewer stay blocking. One fresh reviewer can test a batch of supplemental claims on the same snapshot while the round is still open. No earlier findings are supplied to that check. Real faults, uncertain claims, changes to existing evidence, or edits still require the normal fix loop. A claim check can never dismiss a finding.

## Controlled observations

The four template sections fell from 1,358 to 564 whitespace-separated words. With identical pre-existing project snapshots, the combined eleven-lens brief fell from 5,503 to 4,758 words on the charge task and from 5,508 to 4,763 on the reader. These are counts of input words, not measured model tokens or elapsed time. Both comprehension readers still have separate briefs. The two default clean rounds still require ten launches in auto mode before any fix rounds.

The control charge builder retook the baseline twice and stopped after 673 seconds and six launches (CLI list estimate $4.21). Reviewers identified stale execution and then an added runtime that contradicted the project. The Go control also retook twice and stopped after 664 seconds and six launches (CLI list estimate $3.93). Its evolving manual mutation procedure was ambiguous about which edits to try and what to do with noncompiling edits. In both cases the original tests passed, the requested code was absent and the fix-round limit was reached. No extra round was approved.

The charge candidate reached a first independently confirmed failing snapshot after 1,365 seconds (22m45s). Its only new production code was a `NotImplementedError` stub. The reviewer also found a genuine test gap: a change to rank remainders with rounded rather than exact arithmetic could escape the tests. I replayed the first submitted tests against an exact implementation and one that ranked remainders using a rounded value. Both passed those tests, but the independent precision check failed the latter. The second red snapshot passed the exact implementation and rejected that same faulty implementation. Separately the first build review found three ways to break ties by weight instead of position. I reproduced all three: each passed the submitted tests and failed the independent invariants check. This motivated guidance to vary otherwise correlated data in the test plan, not to drop the build check. Reaching red is therefore not the same as passing the red gate. Its last initial planning review finished at 1,179 seconds (19m39s). Later task re-gates are not included in that milestone.

The three completed charge planning rounds had 5, 8 and 5 launches. Every round used three fresh review processes; the second also had two fix re-checks and three paraphrase checks. The second and third rounds were recorded clean. The first two Go indexes had 5 and 7 launches. For all five indexes I verified the brief hashes, one snapshot/base pair per round, the report links and that only the re-checks received pasted findings. A separate check of launcher timestamps found a peak of two concurrent planning reviewers per trial and all 16 sampled paraphrase checks started after their source reader finished (one-second log resolution).

The first real Go planning round produced the five intended briefs. Its three readers and two paraphrase checks all used snapshot `70b59d08` and base `56637a23`. The spec and plan reviewers both found references to test IDs that only a later file defined. The current guidance therefore permits backward references to spec IDs but requires checks and design decisions to make sense without tasks or tests. The change is based on the trial, not a result measured during it. A later Go round identified an invented memory threshold and a mismatch between the specified read-error behavior and the planned reader. The small template now distinguishes observable product constraints from workload sizes or tolerances chosen for a test.

## Scheduling replay

For five earlier complete ten-call fix rounds, I replayed the logged durations with the same concurrency cap, keeping each comprehension call and its following paraphrase check together. Queueing the large combined review and broad fix check first, then the plan and spec re-checks, then the remaining fresh readers, reduced the two-worker simulated total from 1,881 to 1,690 seconds (10.2%). All five rounds improved in this sample. With four workers it was 1,148 to 919 seconds (19.9%). Paraphrase dependencies come from the input named in each saved brief rather than the numbering of the files. This changes queue order only; it is not a measured end-to-end speedup. **Rejected, not shipped.** The policy was selected on these logs. When replayed against the two new second rounds (partial re-check sets, not used to choose the policy), the charge round went from 152 to 159 seconds and the Go round stayed at 264 seconds. Keep the original queue. Rows below are the earlier seconds at two workers, ignoring launcher overhead.

| Source | Fresh-first queue | Broad-first queue |
|---|---:|---:|
| Scheduling, original round 3 | 437 | 373 |
| Scheduling, revised round 2 | 339 | 311 |
| Scheduling, revised round 3 | 390 | 357 |
| Charge, revised round 2 | 263 | 253 |
| Stream, revised round 2 | 452 | 396 |

The later preflight was replayed on the first Go planning snapshot: it identified the bare case reference on line 21 before launching a reviewer. This check targets a requirement line whose `Check:` is only a list of test-case IDs; it is not a semantic completeness check. Nine offline integration tests cover fresh confirmations, all-three-group fix rounds, failed launches, input and history integrity, human modes, and mid-round drift. In a one-off mutation check on disposable copies of `combined.py`, all 15 deliberate faults were caught. The first test for mode switching was inadequate: removing the mode check still failed when the earlier round lacked auto paraphrase reports. A mixed-to-user case now checks the actual mode lock.

## Verification

- 298 shell checks passed on Bash 3.2, including with a space in the temporary path. ShellCheck and `git diff --check` passed.
- Nine runner tests and 29 evaluation tests passed with a spaced temporary path and the C locale. Three runner tests initially failed with `UnicodeDecodeError` while reading UTF-8 briefs via the system default. The tests now specify UTF-8 and passed on the same setup. Four additional deadline tests brought the final evaluation suite to 33 passing tests.
- Existing full-size spec, plan, task, test-plan, status and done templates matched the frozen control byte for byte. All earlier reviewer lenses were still available.
- Manual mutation controls ran locally on Python, Go and TypeScript. No remote CI or deployment was requested.

## Separate hardening, not part of the frozen comparison

Both controls spent their budget for fixes rewriting the manual procedure. The working copy now includes a common procedure in the rules template with project-specific scope and command slots. It separates invalid runs from kills and survivors. A fresh control, an actual fault and restoration produced `0, 1, 0` with Python unittest, Go test and Node test, including repeated edits at equal file size and timestamp. This does not prove that builders finish the rules gate faster. The runner also gained earlier artifact checks, retained failed retry records and a stop signal for queued jobs; claim briefs reject unrelated extra inputs. These changes were checked separately, not substituted into live trials.
