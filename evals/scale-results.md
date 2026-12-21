# Multi-component evaluation, 2026-12-21

## What was tested

Four fresh synthetic repositories, not customer projects. Each was tested with the native tools, a fresh builder and headless reviewers. The frozen first kit was `d0ba5f9fcd652557` (first 16 digest characters). The trials used auto decisions, a 40-minute wall limit and two concurrent reviewers. M allowed 48 launches and L allowed 72, including readiness. Versioned records stayed in the temporary trial repositories. A subprocess exit of 0, a successful native test suite, and a reviewed final PASS are different things.

| Task | Size | Independent checks |
|---|---|---|
| `workspace` | L | A generated Node workspace with 132 packages and 1,159 modules, a shared API followed by adoption, two transitive app consumers, regression checks through 128 generated account packages, large inputs and formatting boundaries. |
| `migration` | M | Real local SQLite files with existing rows, a trigger, an index and a referencing table. Check backfill, old clients, upgrade/down/upgrade, new writes, independent history and transactional rollback after an injected failure in either direction. |
| `infra` | M | Installed OpenTofu using only built-in `terraform_data` in disposable copies. Validate, format and inspect JSON plans, input rejection, key stability and preservation of the baseline. No remote backend, apply, provider download or deployment. |
| `services` | L | Three local processes over private pipes, temporary SQLite, lost replies after commit, bounded retry, exact request translation, conflicts, restart, account separation and an aborted receipt write. |

All four starter suites passed before work; the private checks rejected incomplete starters. Known-good implementations passed. The private checks detected all 16 deliberately broken versions across the four controls. This qualifies the **grader**, not the builders. The service protocol case, ignored-file guard, deleted-ticket history check and early-exit scoring guard were added to the grader during evaluation. They are not evidence of a pre-registered holdout rate. The frozen projects were not edited to help a run pass.

## Live outcomes

**No live build closed its final gate.** The expanded engine is experimental for these workloads. Keep the supervised small-change recommendation. A correct stop is not a completed delivery.

- **Migration:** the 40-minute cutoff ended the builder at the third build review (`timeout: true`, exit 143, 27 launches). The original SQL was absent from the first red snapshot except for two empty scripts. After implementation the submitted suite, unchanged regression test and 4/4 hidden checks passed. Reviewers still identified legitimate gaps, including non-text SQLite values and preservation of rows no longer linked to a ticket. The initial common reference lacked wrong-version guards required by the submitted tests, so all mutants initially scored `unscored`. I corrected the reference and added an independent wrong-version assertion, then regraded the unchanged submission: 4/4 common faults detected. This is **not** a verified migration. `verify` returned `no reviewed final verdict`.

- **Workspace:** 1,595 seconds, 38 launches. The first planning round caught missing checks for unchanged consumers and a rollback that left broken tests. The second round stopped: a test-plan reviewer included unassigned fields, and its second attempt was interrupted by the host's foreground timeout. The builder preserved the evidence rather than deleting reports. No implementation, 0/4 private checks. The 36 ledger rows did not account for two interrupted launches; usage is partial.
- **Services:** 1,435 seconds, 21 launches. A planning reader prototyped future code and twice returned unassigned mutation inventories. The validator rejected both reports, including actionable concerns about exact identifiers and atomicity. No implementation, 0/5 private checks. Two launches had no final receipt, so usage is partial.
- **Infrastructure:** 1,365 seconds, 30 launches. The new tests failed correctly against an empty configuration and caught all four reference faults. Both test-quality responses included mutation claims about hypothetical implementations, which could not establish facts about the submitted snapshot. Neither was counted. The actual configuration was still empty (0/4). A clean rerun with a clarified red brief (`10d8fe4348834488`) paused after 309 seconds and two launches for user approval of an unverified real-apply assumption. The request explicitly excluded apply. No approval was invented, and no state was applied. This retry did not reach red and does not validate the prompt fix.

## What changed after the trials started

The engine now supports a bounded `run --batch 4`. It checkpoints the existing snapshot and ledger, reuses completed reviews and requires `CONTINUE` on the same inputs until every assigned review has returned. A batch is not permission to edit the work or skip a reader. Only applicable reviewers receive inventory directions. With the corrected parser both saved adverse service replies produce a blocking FIX with the original finding and speculative evidence preserved; the invalid workspace and infrastructure PASS reports remain rejected. No old verdict was changed.

The grader checks all required final readers, a common base and snapshot and the reviewed hash of the done record. It checks ignored infrastructure artifacts on disk rather than relying on Git status alone. Named proof commands run on fresh copies at the assigned task and again at final audit. Test doubles confirmed that a failed second run, a changed proof or a veto from a single final reader prevents verification.

## Offline regression evidence

With known-good reference programs and **scripted reviewer doubles**, the final engine completed the migration and plan workflows in 22 launches each, and both two-task large workflows in 50 launches each. These exercises used real native tests, mutation edits and release commands. The same counts held when interrupted between batches of four launches. The first offline replay classified the missing column, missing output and throwing stub as `unrunnable` rather than failing assertions. After adding explicit assertions to the temporary control tests, all six task pairs independently replayed as failing then passing, with intact ledgers and the expected final reviewers. This verifies orchestration, not the ability of a live builder to finish or the quality of a human or model judgment. The scheduling and receipt changes have not been requalified by a full live run on all four projects.

The local regression run passed 298 shell checks, 51 engine and reviewer tests, 43 evaluator tests and ShellCheck. These are not additional live builds. Remote CI results are separate.

## Limits

The workspace tests import breadth, not every build system or dependency installation. SQLite is not a substitute for production database locking, traffic or cross-region changes. Stateless plans do not establish what a real apply would do against existing state. Local pipes and a single in-flight request per cluster do not prove network, concurrency or distributed availability guarantees. None of these tests authorized access to real infrastructure or databases.
