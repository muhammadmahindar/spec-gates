# Bounded quality trials, 2026-12-21

**Offline controls only.** The [quality profile](README.md#quality-trials) tests a deeper, finite protocol. It is not a new live result. Keep S supervised and M/L experimental. A scripted reader can exercise every branch it is told to take; it cannot establish that a model will find the right defects or finish the work.

## Why a separate profile

The [planning follow-up](planning-results.md#live-follow-up) timed out after 35 launches on the workspace. At the old review depth, even the best remaining path needed 75 launches in total against a cap of 72. That cap was not the cause of the timeout. The new experiment changes both review depth and limits, so do not use it to claim a speedup or retroactively change a grade.

A two-task L control with one rules correction and seven planning groups needing fixes took **92 launches** with the deeper checks. Planning consumed 15, 23 and 15, including eight targeted launches in the second round. The rules correction also needed a targeted recheck. The last four final readers all reviewed the second clean round. A different defect, retry or supplemental mutation can change that count. This scripted replay demonstrates room under the new ceiling, not that any live builder will finish within it.

## End-to-end offline controls

The first frozen quality candidate (`3c1677461ea3468d`, skill digest prefix) ran the trial supervisor, usage wrapper and engine together with **scripted** builder and reviewer commands. The three small cases reused earlier saved solutions; the four larger controls used the known-good fixture implementations and predetermined tests, including test material from the grader. This checks integration, not independent discovery of a solution, test-writing skill or generalization. No model was called by these controls.

| Control | Tasks | Reviewer launches | Replayed red / build snapshots |
|---|---:|---:|---|
| Python split, Go first repeat, TypeScript latest | 1 each | 21 each | 2 assertions / 2 passing each |
| SQLite migration | 1 | 29 | 2 assertions / 2 passing |
| Local infrastructure plans | 1 | 29 | 2 setup errors / 2 passing |
| Node workspace, three local services | 2 each | 67 each | 4 assertions / 4 passing each |

Each frozen engine's `verify` returned `VERIFIED`. The controls checked all 255 receipts, observer hashes, matching bases and snapshots, all required roles and unchanged reviewer-visible work across clean rounds. The actual native suites and original regressions passed. As a fixture sanity check, the saved or reference solutions passed 33/33 private probes and their tests detected 29/29 common faults. Do **not** treat those scores as live or held-out results. Both infrastructure red checks failed in setup and did not earn automatic assertion credit. No infrastructure was applied.

## Stops and evidence

- Before the repair, a plan could go from rejected A to rejected B back to A and reach red under scripted passing answers. A formatting-only change to rejected mutation JSON also started another build review. The engine now refuses an unchanged fix and stops on a cycle within a gate. Clean confirmations and a genuine mutation correction with a fresh recheck still run.
- In an offline concurrency exercise, one failed reviewer counted against the limit, the last of 192 reservations returned a result, and 12 competing requests beyond the ceiling were refused. The harness tests also use short clocks and local processes to exercise the wall and idle stops.
- A real engine baseline question stopped a scripted builder after one reviewer launch. A separate rules STOP halted it after two. Neither had a reviewed final record. The first probe exposed a grader crash on null model metadata. The unchanged files graded as incomplete usage after the fix. Tests cover truncated replies without discarding the other observed usage.
- Across all 11 task starters, standard preparation matched the previous runner for plain, skill and baseline-only setups: same starter trees, normalized requests, supplied skill digests and applicable launch limits. This checks 33 preparations, not 33 model runs. The observer itself changed to signal a refused launch. Use a frozen copy to reproduce a historical observer hash.

## Follow-up checks

A simulated user-mode run showed that the engine asked for another edit when it needed a second reading of the same tests or code. It now explicitly requests unchanged confirmation. A changed design with a new external obligation cannot start a second owner decision during confirmation. A missing mutation file is reported rather than causing repeated prompts. Changing whitespace in a survivor explanation, or editing a claim the suite never used, no longer buys a new review. When the profile itself is pinned by an earlier approval, a rules finding stops for a new owner gate instead of inviting a disallowed fix.

In the initial full macOS evaluator run, a disappearing process group raised `PermissionError` and prevented a stop report. The runner now waits for the leader, checks remaining workers during a bounded grace period, and records any cleanup error separately. A first mutation comparison had invalid clean and restored controls for the same reason; after repair all eight faulty variants failed their intended assertions and both controls passed. These variants exercised input cycles, ineffective mutation edits, review depth, repair extensions, launch refusals, idle progress, owner decisions and profile checking.

The first supervisor also accepted a fabricated `FINISHED` state with no reviewed work. The follow-up runs the frozen engine's actual `verify` command before it can return normally. A disposable intact copy passed; editing its final record failed. Stopped or ambiguous runs keep their metadata, and multiple ledgers leave the review grade unscored. The clock counts short-lived sampled product changes but not file touches, reviewer-directory clutter or mutation backups. A slow checkpoint read cannot extend the wall budget. Separate process tests reproduced native suite workers surviving cancellation and checked that the supervised engine now stops them, including when the engine itself runs in a different session.

The integrated candidate (`e3d0d36d1541c496`) repeated the seven controls with automatic closing verification. The same 255 launches, native outcomes and two setup errors were observed. It also repeated the 92-launch correction pattern. Three more faulty copies failed clean/fault/restored comparisons as expected: comparing cycles by raw tree ID, counting padding as a new claim and asking to edit a pinned profile. These checks do not establish a live delivery rate.

Follow-up regressions cover a policy excluded by Git ignore rules changing during an owner question, generated rules or specs edited between confirmations, reordered independent mutations, unused baseline explanations, setup consuming the wall budget, and cancellation while a shell helper still holds output open. A cancelled command must stop the engine, never supply a successful red gate.

The follow-up kit (`bbe6d3fda65fe764`) again completed all seven controls with two clean ordinary rounds, 255 checked receipts and matching independent verification logs. The same red/build classifications, private scores and common-fault outcomes held. The 92-launch correction control also passed. Seven further faulty variants failed assertions with passing clean and restored controls, including setup overrun, idle noise, an incorrect verification response and cancellation of a command with a live helper.

## Can a second clean reader stop closure?

In a small signed-addition control, a planted defect returned `3` for `add(0, -3)`. The initial tests missed it. The first correctness reader was scripted to pass; the second was scripted to run the missing example. With ordinary defaults, `verify` returned `VERIFIED` after 17 launches even though the independent check still failed. With two ordinary clean rounds, the second reader required a fix and `verify` refused closure. A regression test failed before the fix. After the correction, the targeted recheck and two clean rounds ran, the independent example returned `-3`, and verification passed after 24 launches. This demonstrates that the second reader has a veto, **not** how often a real reader will catch an overlooked case.

## Additional native check

After freezing `bbe6d3fda65fe764`, a separate C11 library was used without changing the skill or adding a language branch to the runner. A scripted builder added Gregorian month lengths alongside an existing quarter function. Both red rounds compiled and failed a native assertion; each build ran six manual mutations. All 21 scripted receipts matched, both clean readings saw the same work, and the frozen verifier passed. An external calendar oracle agreed on 5,600 year/month inputs (400 years, months 0 through 13). The native tests caught four deliberate faults on a different working implementation, with passing clean and restored controls. This is a transfer check for the machinery, not an independent live builder or a measure of defect discovery.

## Policy handoff

A simulated editor save changed a command between the snapshot comparison and the decision write. The earlier engine accepted the later file. The follow-up (`b75022ea3a48e285`) keeps the digest from the question and rechecks it at approval. The regression test rejects the changed file, permits approval of the restored file and prevents a later command swap. A separate read-only recheck confirmed that the engine parses the pinned bytes. The C11 control retained all its checks after this change.

The policy-pinned revision repeated the seven-project matrix. All 255 scripted receipts and the independent `verify` logs matched. All 18 build replays passed. Of the 18 red replays, 16 were assertion failures and the two infrastructure runs still showed setup errors. The same 33/33 private probes and 29/29 common faults passed the fixture sanity check. These were repeated controls, not new model trials.

Local regression results: all 82 workflow tests passed on macOS and isolated Linux. All 66 evaluator tests passed on macOS; 57 passed on Linux and nine were skipped for missing Go, TypeScript, Node or OpenTofu tooling. The shell suite passed 307 checks on macOS and 306 on Linux. ShellCheck and the offline audit also passed. The shell suites and macOS evaluator ran before the final policy-only adjustment; after it, both workflow suites, the Linux evaluator and the native control matrix ran again. These are not hosted CI results.

## What would establish an improvement

Use fresh projects and matched starts under the same profile. Count a delivered change only when the frozen engine verifies it, the scope and decisions are legitimate, the required review evidence is intact, and the native regressions, independent probes and common behavioral mutations support it. Report unscored mutations separately. Preserve every attempt, including correct owner stops, and never select only the best rerun. Compare delivery by workload before comparing time or cost. A faster decision and a larger budget are not delivery results.
