# Engineering standards

The bar every artifact and every change is held to. Reviewers get the sections their lens names, word for word.

## Contents
1. Test-driven development
2. Test plan: risks, cases and types
3. Test quality
4. Mutation testing
5. Forbidden fixes (hacks)
6. Design and simplicity
7. Lifecycle checklist
8. Small tasks in dependency order
9. No comments in code
10. Baselines and test scope

## 1. Test-driven development

Every task is built red, green, refactor:

1. **Red.** Write the tests the task lists, before any production code. Run them, save the output, and check each fails for the right reason: an assertion about the missing behavior, or a "not implemented" error from a stub. Where a stub's error stops the whole run at the first case (a Go panic, for example), also save a verbose run and one run per listed case, so every case's reason is on record. A typo, a syntax error or a broken fixture is the wrong reason. In any language, you may add a stub for a new function, class or module so the test can load it. A stub holds no behavior: its body only throws a "not implemented" error. It may declare the types, interfaces and signatures the tests need, without logic.
2. **Green.** Write the simplest production code that makes those tests pass. You may change a red-gated test's shape (a signature, an argument, a setup detail) when the code shows the interface should differ, as long as what it asserts stays the same; the build gate reviews every test change since red. You may strengthen a test (add or tighten assertions, never loosen) to kill a surviving mutant, recorded under "Added during build". Removing, weakening or otherwise changing an assertion is a change to the test plan and goes back through review.
3. **Refactor.** With all tests green, clean up: remove duplication, improve names and structure, apply sections 6 and 9. Run the tests again. Behavior must not change in this step.

What "red" means for each kind of task. In every kind, listed characterization tests pass at red, because they pin behavior that must not change.
- **New behavior:** the listed new tests fail. A listed test that already passes (for example, because an earlier task covers that boundary) is marked "already covered" in the red output; the red reviewer judges whether that is true or the test is wrong.
- **Bug fix:** a test that reproduces the bug fails, because of the bug.
- **Change to existing behavior:** first run the characterization tests and the existing tests that cover the behavior, and save that passing run. Then edit the existing tests the test plan lists as changing, so they assert the new behavior and fail. Red is: characterization tests pass, and the listed changed tests fail.
- **Removing behavior:** delete or change only the tests the test plan lists against the requirement that removes it.
- **Pure refactor:** characterization tests pin the current behavior and pass before and after. Red means "pinned".
- **Docs, config, CI, infrastructure, UI layout:** the test is a check that fails before the change and passes after: a schema or policy check, a validator, a plan against local fixtures, offline infrastructure tests (for example `terraform validate` and `terraform test` with mock providers, or assertions on `cdk synth` output), a link check, a component or visual test, a local build. A requirement that only a real deployment can prove is a success criterion marked "after release", which the user accepts at the done gate.
- **Recorded expected outputs** (Jest or Vitest snapshots, screenshots, golden files): the test is written in red and fails there because no recording exists yet. Every run outside the one green step that makes recordings uses the tool's no-write mode (for example `jest --ci`, Playwright `--update-snapshots=none`, `INSTA_UPDATE=no`), so no command quietly writes one; RULES.md writes its commands that way. The recording is made in green and listed in `reviews/4b-T<n>-recordings.md`, and the build gate's correctness reviewer checks each recorded file against the spec. Updating an existing recording is a Part C change.
- **Prose-only docs:** where no meaningful automated check exists, the task says "no automated check", skips the red gate, and the build gate's correctness reviewer reads the text against the spec. Never write a check that only greps for a sentence you are about to add.

## 2. Test plan: risks, cases and types

Good test plans come from risks, not checklists. Choose examples that distinguish the required rule from a plausible wrong one. When two inputs usually vary together, hold one fixed and vary the other. For ordering or grouping include ties with unequal secondary values and near misses, not just identical records. The test plan has three parts.

**Part A: risk sweep, once per change.** Go through every category and type below for the change as a whole. For each, say which requirements it applies to, or that it does not apply and why, once, in a single table. This proves nothing was skipped without making every requirement repeat the same "not applicable" lines.

**Part B: cases per requirement.** For each requirement, list only the cases that apply, each with an ID, type, category, setup or input, and a specific expected result someone could write an assertion from. Every category Part A says applies to a requirement has at least one case for it. Every acceptance scenario in spec.md has at least one case that runs it as written (usually integration or end-to-end). Every success criterion is marked "checked locally" or "after release": one checked locally has a case or a measurement step, and one checked after release (real traffic, a business metric) says how and when it will be checked. Only the ones checked locally become rows in done.md.

**Part C: existing tests changed.** List every existing test that will change or be deleted, the requirement that changes or removes the behavior it checks, and the change. Only listed tests may change that way. Deleting or weakening an existing test needs the user's approval in every DECIDE mode.

**Case categories**
- Main path: the normal use the requirement describes
- Boundaries: zero, one, many, the exact limits, one past each limit
- Invalid input: wrong type, wrong format, missing fields, too long, hostile input
- Empty and large: empty collections and strings, very large inputs and volumes
- Failure of what it depends on: a service down, a timeout, a partial failure, a retry, a disk full
- State and order: repeated calls (idempotency), out-of-order events, concurrent access, races
- Permissions and security: unauthenticated, wrong role, another tenant's data, injection, secrets in output
- Existing data and upgrades: old records, migrations both up and down, backward compatibility of APIs and stored formats
- Time and locale: time zones, daylight saving changes, clock skew, dates, currencies, encodings
- Accessibility (user interfaces): keyboard use, screen reader labels, contrast, focus order
- Regression: one case per bug fixed, reproducing that bug
- Characterization: current behavior the change could affect that no existing test already pins. Where existing tests pin it, cite them by name instead of writing new ones.

**Test types**
- Unit: one function or class, fast, no I/O
- Integration: real collaborators across a boundary (database, file system, queue), using local throwaway instances
- Contract or API: the shape and meaning of an interface, checked from the consumer's side
- Component (user interfaces): a component rendered with its real behavior, driven the way a user would
- End-to-end: one user flow through the real system, kept to the few flows that matter most
- Property-based: invariants checked over generated inputs; use for parsers, transformations, math and anything with a clear rule
- Visual or accessibility checks (user interfaces): automated accessibility rules; visual comparison only where layout is a requirement
- Policy and plan checks (infrastructure as code): policy-as-code (for example cfn-guard, conftest, tflint, checkov) and plans against local fixtures, never against real accounts
- Performance: only where a requirement states a measure; assert against that measure
- Security: authorization, input validation, secret handling

## 3. Test quality

- Test behavior through public interfaces, not implementation details. A refactor that keeps behavior should not break a test.
- One reason to fail per test, and a name that says the behavior and the condition.
- Deterministic: no sleeps, no real clock (inject time), no network to real services, no order dependence. Property tests use random seeds that are printed on failure, so any failure can be replayed, and failing inputs are kept as regression cases.
- Isolated: each test sets up and cleans up its own state.
- Mock only at boundaries you do not own (third-party APIs, the clock, randomness). Prefer fakes over mocks. A test that only checks that a mock was called is not a behavior test.
- Assertions check the result that matters, specifically. Not just "no exception" or "not null".
- Fast enough to run on every change. Slow suites (integration, end-to-end) run in a task's test scope only when the task touches what they cover (section 10).

## 4. Mutation testing

Passing tests prove little on their own. Mutation testing makes small changes (mutants) to the code, such as flipping a condition or removing a line, and checks that some test fails for each one. A surviving mutant means the code can be wrong without any test noticing.

- **Scope:** mutants on the production lines each task changed. Use the tool's line or diff option where it has one (for example Stryker `--mutate file:lines`, cargo-mutants `--in-diff`, PIT `scmMutationCoverage`, mutmut with a paths filter). Where a tool can only mutate whole files, run it on the changed files and treat survivors outside the changed lines as information, not findings.
- **Not for declarative files:** templates, stylesheets, YAML, JSON, Terraform and other configuration get the checks in section 1 instead.
- **Tool:** the project's own if it has one; otherwise the standard tool for the language, for example Stryker (JavaScript, TypeScript, C#), mutmut or cosmic-ray (Python), cargo-mutants (Rust), gremlins or go-mutesting (Go), PIT (Java, Kotlin), Infection (PHP), Mull (C, C++). Configure it to skip mutators on log calls and message strings where it allows, and to run only the tests that cover each mutant (for example Stryker `coverageAnalysis: "perTest"`), so a run fits in a review. Add its reports and temporary folders to `.gitignore`, so snapshots leave them out. Adding a tool is a dependency change: the user approves it, and it is installed in the step 0 setup.
- **Manual:** when there is no mutation tool, use the manual procedure in the RULES.md template. Fill the project's scope and command before the baseline; don't invent an operator catalogue or install another runtime. At baseline sample one existing file. During build cover changed production logic, including computations and effects even if no branch or return line changed. Keep actual edits, command output and exit statuses, not a reconstruction. In step 4b save these with the table (file, line, change, failed test or “survived”) as `reviews/4b-T<n>-mutation-output.md`. The tests-and-mutation reviewer checks the table and adds its own mutants.
- **Run locally.** Test each mutant against freshly loaded code, not a cached build of the previous version. A stale run is neither a kill nor a survivor: fix the test command and rerun the affected mutants. Adding incremental mutation testing to CI is a separate decision for the user, never part of a task.
- **Bar:** every mutant on changed lines is killed, equivalent, or an accepted survivor:
  - **Equivalent:** no test could ever tell it apart, because behavior is identical.
  - **Accepted survivor:** killing it has no value. Allowed reasons only: log or message wording, metric or label names, presentational values (a color, a spacing) that no requirement states, performance-only settings (such as a cache size) with no stated measure, or an exhaustiveness check the language or type checker requires (for example the `default` branch of a switch over every enum value). Any other unreachable code is dead code (section 5): remove it.
  The main agent writes the claim, never the judgment. A fresh reviewer must validate every claim in a clean build round. The tests-and-mutation lens judges existing claims. When a reviewer discovers a new possible equivalent or allowed survivor, a separate fresh claim-check reviewer can judge the supplemental claim in the same still-open round, on that exact snapshot. This does not resolve findings or cover later changes. Unproven or invalid claims block closure. Retest survivors and revalidate claims after changes.
- **Killing a survivor** means adding or sharpening a test that checks real behavior, never a test that only exists to trip that one mutant (for example, asserting on an internal constant). Add each new test to the test plan under "Added during build" with an ID; the build gate reviews it there. A mutant that removes cleanup (closing a handle, deleting a temporary file, releasing a lock) is killed with a fake or a check on the resource, never accepted. A survivor can also show the code is more complex than it needs to be; then simplify the code instead.

## 5. Forbidden fixes (hacks)

No change may contain any of these. A reviewer who finds one reports it as a blocker.

- An empty catch, or a catch that hides an error (swallowing it, or logging and carrying on as if it worked). Boundary handlers that catch, report the failure and return an error result (an HTTP error handler, a worker loop that records a failed item) are fine.
- Suppressions that silence a checker to hide a real problem: `@ts-ignore`, `@ts-expect-error`, `@ts-nocheck`, `eslint-disable`, `# type: ignore`, `# noqa`, `# pylint: disable`, `//nolint`, `#[allow(...)]`, `@SuppressWarnings`, `# shellcheck disable`, casts to `any` or `as unknown as`, a non-null `!` that only silences the checker. The same goes for comments or config that exclude code from coverage or mutation (`/* istanbul ignore */`, `/* c8 ignore */`, `# pragma: no cover`, `// Stryker disable`, `# pragma: no mutate`, exclude lists). A line-scoped suppression is allowed only when the checker is wrong (for example a third-party library with no type information), the reason is written under "Suppressions" in plan.md, and the build gate's reviewer agrees.
- Audit ignore entries that hide a vulnerability
- Deleting, skipping or weakening a test, assertion, snapshot or tolerance, except the changes listed in Part C of the test plan
- A special case for one input, one error message, one tool name or one test; hard-coded values that make one case pass
- A guard at the symptom (for example `if (x == null) return`) when the bad value comes from upstream. Fix the source.
- Sleep, delay, retry or a longer timeout that hides a race or an ordering problem
- Disabling a feature, check, validation, lint rule or type rule; lowering strictness or a coverage or mutation threshold
- Editing CI, build or checker config to make a check pass. Edit it only to fix a confirmed bug in it.
- `|| true`, `continue-on-error`, `allow_failure` or `--no-verify` used to let a failing check through. An `|| true` whose exit status the next line handles on purpose (a `grep` that may match nothing, followed by a check of its output) is not hiding anything.
- Editing a migration that may already have run anywhere. Write a new one.
- Commented-out code, dead code, or a TODO in place of a fix
- Test-only branches or mocks in production code
- Copying logic instead of fixing or reusing the shared function
- A new dependency only to get around a bug
- Editing ignored files (dependency folders, local config, caches) so checks pass. Snapshots leave ignored files out, so no reviewer would see the change.

A rule exception the user approved and recorded in RULES.md (for example, turning off a lint rule that conflicts with section 9) is not a forbidden fix. Reviewers judge against RULES.md.

If the right fix needs a redesign or a rewrite, do the redesign: change the plan and send it back through review. "It would mean rewriting this" is never a reason to hack. If the right fix needs a decision only the user can make, stop and ask; do not ship a workaround meanwhile.

## 6. Design and simplicity

- **Simplest thing that meets the requirements.** No speculative generality, extension points, flags or layers for needs no requirement states.
- **Follow the codebase.** Use the patterns, libraries and conventions the project already uses for similar problems, unless the plan names why not.
- **Reuse before writing.** Search for an existing function, type or module first. Prefer a well-maintained standard library or established open-source library over new custom code.
- **Data structures fit the access pattern.** Choose by how the data is read and written (lookup by key, ordered traversal, membership, queue). State the expected sizes, and pick structures and algorithms whose complexity fits them. Make invalid states unrepresentable where the language allows (types, enums, value objects).
- **Design patterns only where they remove real complexity.** Name the pattern and the problem it solves in the plan. A pattern with one implementation and no second use coming is usually overhead.
- **Single responsibility, clear boundaries.** Modules and functions do one thing. Dependencies point toward stable code. Pure logic is separated from I/O, so it is easy to test.
- **Names say what things are and do.** Small functions, shallow nesting, early returns, named constants instead of magic numbers, no clever tricks.
- **Errors are explicit.** Fail fast on invalid input at the boundary. Errors carry context. No silent fallbacks.
- **No duplication of knowledge.** One source of truth per rule or value, but no premature abstraction over two things that only look alike.

## 7. Lifecycle checklist

The plan covers each item, or says "not applicable" with a reason. The plan template lists the same items.

- **Requirements:** every requirement is testable and traced to tasks and test cases
- **Design:** alternatives considered and the reason for the choice; data structures and patterns named
- **Security:** authentication and authorization, input validation, secrets, dependencies (run the project's audit command), data privacy
- **Data:** migrations are reversible or have a written recovery path; backward compatibility of APIs and stored data
- **Observability:** logs, metrics or traces for the new behavior and its failures, without secrets or personal data
- **Performance:** expected load and sizes, plus any limits a requirement states
- **Rollout and rollback:** how it ships (feature flag, staged, all at once) and how to undo it
- **Documentation:** user docs, API docs, README and changelog updated as tasks
- **Version control:** small changes, one task at a time, following the project's branch and commit rules
- **Quality gates:** build, format, lint, typecheck, tests, mutation, dependency audit; all run locally and recorded in RULES.md

## 8. Small tasks in dependency order

A large task does not fit in one focused reading. Whoever builds or reviews it starts skimming, and details from the spec, plan or test plan get dropped. Keep every task small enough to hold whole in mind at once.

- **One behavior or one coherent change per task.** Split independently testable behaviors. Keep inseparable requirements together when splitting would force an earlier task to hide errors, break its contract or introduce deliberately wrong behavior just to make a later test fail. Explain that boundary in tasks.md.
- **Size by changed lines and reading load:** roughly 150 changed production lines and about 10 or fewer new test cases. File count is not the measure: a thin slice through several layers (route, handler, store) may touch more files and still be small. If a reviewer cannot hold the task in mind in one sitting, it is too big, whatever the numbers say.
- **Never split one behavior by test category** (for example, a separate "boundary cases" task). Each task ships a behavior with all of its cases. If one behavior needs far more cases than the size guide, the behavior wins over the number: split it into smaller sub-behaviors (one rule, one input format, one error kind), each with all of its cases.
- **Each task leaves the system working.** After every task the code builds and the tests pass, judged against the baseline (section 10). Prefer thin vertical slices over horizontal layers (all the data layer, then all the logic).
- **Explicit dependency order.** Every task lists the tasks it depends on. tasks.md lists tasks in an order where every dependency comes first, with no cycles. Build strictly in that order, and start a task only after every task it depends on has passed its build gate.
- **Fresh reading per task.** At the start of each task, read its entry in tasks.md, its test cases, the requirements it covers and the plan sections it touches from the files, not from memory.

## 9. No comments in code

Comments go stale: code changes, the comment does not, and AI agents in particular rarely update them. So code, tests, scripts and config files written or changed under this skill contain no comments: no explanatory comments, no docstrings or doc comments, no TODOs, no commented-out code. Markdown documents and prose docs are not code. The code says what it does through names, types, small functions and tests. The why lives in spec.md and plan.md, which the gates review. Before the done gate, the drift gate checks them, the repository's docs and earlier specs that describe behavior the change altered against the code; what it finds goes through "Changing an approved artifact".

- **Allowed only where a tool needs a comment to work or policy requires it:** a shebang line, a license or copyright header the project requires on every file, directives that must be written as comments (for example `//go:build`, encoding or `frozen_string_literal` lines, generated-code markers), a suppression allowed under section 5, and comments a recorded exception in RULES.md requires.
- **Generated files** that a tool writes and nobody edits by hand (protobuf output, lockfiles, migrations a framework generates) keep whatever comments the tool writes. A generated file that is edited by hand follows this section.
- **Comments a tool reads as code:** type annotations in comments where the project type-checks them (for example JSDoc types under `tsc --checkJs`) and annotations a generator parses (for example OpenAPI route annotations). They hold only what the tool reads, never prose, and the rules gate records in RULES.md that the project uses them.
- **Existing comments:** leave comments you did not write alone, unless your change makes one untrue. Then update or remove it, since an untrue comment is a defect.
- **Project rules that require comments** (for example a lint rule demanding docstrings on public functions, or API reference docs generated from doc comments) conflict with this rule. The rules gate reports the conflict, the user decides which rule wins, and the decision is recorded in RULES.md. A config change the user approved that way is not a forbidden fix.
- If code seems to need a comment to be understood, rename, extract a function, or simplify instead.

## 10. Baselines and test scope

Real repositories often have failures before any change: a failing test, lint warnings, an audit advisory with no fix yet. A change is judged on what it adds, not on what was already there.

- **Baseline:** in step 0, take a snapshot and run every command in RULES.md on it in a copy exported from it and prepared with the scratch setup, as reviewers' copies are (running setup in the main tree could break it: `npm ci` deletes installed packages), and save the outputs, with how long each took, the setup included. Leave out the task test scope, the single-test command and mutation on changed files, which have nothing to target yet. Run the test suites twice: a test that fails in only one run is flaky. Run the mutation command once on a small existing file, scaled to a task's size (the mutation sample), and save its raw output, command, run time and survivors. Each take k saves its files as `reviews/0-baseline-<k>-*.txt`, the mutation sample as `reviews/0-baseline-<k>-mutation.txt`. Show the user any existing failures, flaky tests and surviving mutants in the mutation sample once; for each, they accept it as the baseline, or stop the change so it can be fixed first in a separate change, in every DECIDE mode. Record the decisions, the known flaky tests and the baseline snapshot in RULES.md, pointing at the saved outputs instead of copying numbers. Reviewers' copies never hold `reviews/`, so gates that compare with the baseline get those outputs as input files. If a file outside the specs folder changes after the take, or tooling or the Commands change later (a new checker, a changed config, a command prefix), take the baseline again as the next k, on the baseline snapshot with only the changed files, RULES.md and goldfish.conf laid over it, never on code the change wrote; show the user any new failures, flaky tests or survivors for a decision, and update RULES.md's Baseline section to the new snapshot and files.
- **Fresh test runs:** use the project's own toolchain. When builds, caches or long-lived processes can reuse stale code, show that a same-size failing edit made within one timestamp tick is picked up and restoring it returns the tests to green. Record that invocation for all applicable test commands in RULES.md. One control in the baseline mutation sample can supply the evidence for a shared invocation.
- **Reviewer timeout:** TIMEOUT in goldfish.conf, in seconds, is at least three times the longest a review takes, the sum of the scratch setup's, the full suite's and the mutation sample's baseline run times (a reviewer's setup.log also records its setup time). It is never below the 3600-second default, because a reviewer's reading and reasoning take far longer than the commands on a small project. A reviewer that times out on a task too large for the timeout is a sign to split the task. Otherwise raising TIMEOUT is a goldfish.conf change like any other: inside the open rules gate it follows DECIDE, and after that gate closed it needs the user's approval and a new rules gate.
- **Flaky tests:** a reviewer re-runs a failing test once before reporting it. A known flaky test failing is not a new failure. A test that turns flaky during the change is a finding.
- **Each gate judges "no new failures or warnings"** against the baseline, never "everything passes" on a repository that did not pass before. Accepted baseline failures are listed in done.md under "Left open".
- **Task test scope:** each build gate runs the tests that cover what the task touched (the project's affected-tests command, or the test files for the changed packages and their dependents), plus slow suites only when the task touches what they cover. RULES.md says how to select them, per package in a monorepo.
- **Commands that take the changed files:** test selection and mutation scope read the changed files on stdin, one path per line, and each command filters and joins the list itself. For example `grep -E '\.[jt]sx?$' | xargs -r npx jest --ci --findRelatedTests`, or for Stryker, which wants one comma-separated list of production files, `f=$(grep -E '^src/.*\.ts$' | grep -vE '\.(test|spec|d)\.ts$' | paste -sd, -); [ -z "$f" ] || npx stryker run --mutate "$f"`. The main agent pipes in `snap.sh files <task base>`; a reviewer pipes in `git -c core.quotePath=false diff --name-only --no-renames --diff-filter=d HEAD~1 HEAD` in its copy. Both give the same list: added and changed files, without deleted ones, with renames as the new path. Never select by a commit or by uncommitted changes in the main tree: earlier tasks' work is uncommitted there too.
- **Full suite:** runs at the done gate, and on a task whose dependents cannot be determined: root build or CI config, the toolchain, or a module the affected-tests command cannot trace. If the full suite cannot run locally (too slow, or needs systems that are not local), RULES.md names a done-gate scope instead, for example the union of all task scopes plus the slow suites they touch, and the user approves it at the rules gate. That scope then also stands in for the full suite at build gates.
- **Dependency audit:** it usually needs the network, which reviewers do not use. The main agent runs it and saves the output; reviewers compare the saved output with the baseline's.
- **Scratch copies:** reviewers work in an exported copy of the project. `SETUP` in goldfish.conf is the scratch setup command that makes that copy runnable without the network and self-contained: an offline install from the lockfile and the local package cache (for example `npm ci --offline`, `pnpm install --offline`, `uv sync --offline`, `cargo build --offline`), or, only where no offline install exists, a copy of the dependency folders (`cp -Rc` on macOS clones cheaply) followed by the package manager's own link step, so workspace links point inside the copy. A copy carries any edits to the main tree's ignored folders into the review, so RULES.md records it as a known gap. The main tree's path is in `$GOLDFISH_MAIN` during setup only. Never symlink into the main tree: workspace packages and editable installs would then resolve to the main tree's live files, not the snapshot, and the reviewer's writes would land there. Build-output folders (`target`, `dist`, `.next`) are rebuilt in the copy, never linked. Shared toolchain caches and package stores in the home folder (the Go module cache, `~/.m2`, `~/.cargo`, the npm cache) are fine to use. The setup must be safe to run twice. The rules gate reads its output. Setup and reviewers get the same clean environment; toolchain variables the commands need (for example `JAVA_HOME`, `DOCKER_HOST`) are named in goldfish.conf's `ENV`. A Python virtual environment is created inside the copy by the setup (for example `uv sync --offline` makes `.venv` there) and is never passed in as `VIRTUAL_ENV`, which would point at the main tree's.
