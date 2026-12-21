# Templates

Keep each artifact short enough that a stranger can review it in one sitting. Write for a reader who has none of the conversation: name things fully, define terms, link files by path. Lines in a template that start with `> ` tell you what to write: follow them, then delete them. Fill in each `<...>` slot and `...`, keep the one alternative of `a | b` that applies, and replace sample IDs, rows and values (R1, T1, R1-C1, a sample table row or config line) with the artifact's own. Everything else, such as headings, table headers, labels and a task's "Done when" line, stays as written. Put code, regular expressions and commands below a table, never inside a cell, where `|` breaks the table and an escaped `\|` is copied as written.

## RULES.md

```markdown
# Project rules

Version: 1.0.0   Ratified: <YYYY-MM-DD>   Last amended: <YYYY-MM-DD>

> Read by every step and every reviewer. Each rule must be checkable: a reviewer should be able to say "broken" or "kept" with evidence.

## Source of truth
- Other rule files that also apply: <CLAUDE.md, AGENTS.md, CONTRIBUTING.md or others, or "none">

## Rules
1. <rule> — Why: <one line>
2. ...

## Exceptions approved by the user
- <rule or standard> — <exception, for example a docstring lint rule turned off because code has no comments> — approved <date>
- Comments a tool reads as code (engineering-standards section 9): none | <which, e.g. JSDoc types checked by tsc --checkJs>
- Comments another rule requires (engineering-standards section 9): none | <which, and the user's decision>

## Commands
> Copied into every reviewer brief. Use the project's real commands. Write "none" when the project has none, and "manual" for mutation testing done by hand. Commands that take the changed files read them on stdin, one path per line, and filter and join them themselves (engineering-standards section 10).
> Before the baseline, establish one way to run fresh tests and use it consistently in the full, task, single and mutation commands. If an edit can hit a stale build, use a clean output/cache location or the toolchain's rebuild option. Disabling cache writes does not guarantee fresh reads.
- Build: `<command>`
- Format check: `<command>`
- Lint: `<command>`
- Typecheck: `<command>`
- Full test suite: `<command>`
- Task test scope: `<reads the changed files on stdin, per package in a monorepo, e.g. grep -E '\.[jt]sx?$' | xargs -r npx jest --ci --findRelatedTests>`
- Done-gate scope: full suite | `<what runs instead, when the full suite cannot run locally; approved by the user>`
- Single test: `<command pattern>`
- Mutation on changed files: `<reads the changed files on stdin, e.g. f=$(grep -E '^src/.*\.ts$' | grep -vE '\.(test|spec|d)\.ts$' | paste -sd, -); [ -z "$f" ] || npx stryker run --mutate "$f">` | manual
- Dependency audit: `<command>` (run by the main agent; reviewers read its saved output)
- Suites safe to run in parallel: yes | no (<why: fixed port, shared container, test database>)
- Scratch setup, extra variables, reviewer model and timeout: see goldfish.conf
> Manual mutation only: keep the following procedure, filling its two slots with this project's paths and exact test command. Omit it when using a mutation tool. Do not add an exhaustive list of per-language operators.

Manual procedure: target <production files or patterns, exclusions> on changed lines (at baseline, one existing file). For each branch, condition, computation, state change and return value in scope, try at least one plausible wrong behavior, e.g. flip a boundary, change a computed value or omit an effect. These are alternatives, not a checklist. Start with a passing control. Apply one edit in a fresh disposable copy, confirm the diff, run `<fresh test command>` and capture the actual diff, output and exit status. Discard that copy; verify the unmodified control still passes. Reuse a prepared scratch copy only if you restore and compare it to the original between edits and demonstrate that the command picks up same-size changes. A test detecting the fault is a kill; green is a survivor. A build error, stale run, empty selection or unapplied edit is neither: record it and try a valid replacement. If none can be tested, report “not shown”, not a pass.

## Amendments
Every change needs the user's approval and a new rules gate. Version: MAJOR when a rule is removed or redefined, MINOR when a rule or section is added, PATCH for wording.
- <YYYY-MM-DD> <old version> → <new version>: <what changed> — approved by the user

## Baseline
Taken on snapshot <baseline snapshot> in change <NNN-slug>; outputs and run times in that change's <reviews/0-baseline-<k>-*.txt for take k>, the mutation sample in <reviews/0-baseline-<k>-mutation.txt>, given to the gates that compare with the baseline as input files.
Copied from: none | the take on snapshot <earlier baseline snapshot> in change <NNN-slug>
Retaken from: none | <previous baseline snapshot>, after <the Commands or tooling change>
> Point at those files; do not copy numbers from them. This section is a record, not a rule: rewriting it in step 0 or after a retake is reviewed by the rules gate that follows and changes neither the version nor the Amendments list.
> Existing failures, flaky tests and surviving mutants on the starting state, and the user's decision for each.
- <command or mutation sample>: <failure or surviving mutant, as named in its file> — accepted as baseline | this change stopped until the separate change <NNN-slug> fixes it
- Known flaky: <test> — <file that shows it failing in one of the two baseline runs>
```

## goldfish.conf

Read by goldfish.sh from the reviewed snapshot. KEY=value lines and blank lines; goldfish.sh refuses other keys and comment lines (engineering-standards section 9).
- `SETUP`: the command that makes a reviewer's copy self-contained and runnable offline, never a symlink into the main tree.
- `ENV`: extra environment variables setup and reviewers need, by name, space-separated. Never `VIRTUAL_ENV`, and never a variable goldfish.sh already passes or sets (PATH, TMPDIR, HOME, GOLDFISH_MAIN, user, shell, terminal, locale, time zone, proxy, certificate, auth and provider variables): goldfish.sh refuses those.
- `MODEL`: the reviewer model; leave it empty for the default.
- `TIMEOUT`: seconds for setup and review together, sized by engineering-standards section 10.

```
SETUP=npm ci --offline
ENV=JAVA_HOME DOCKER_HOST
MODEL=
TIMEOUT=3600
```

## status.md

```markdown
# <NNN>-<slug>

Size: S | M | L      Decide: mixed | user | auto      Max rounds: <n>      Clean rounds: <spec, plan and combined n; others n>
Current step: <0-5>   Current task: <T<n> or ->   Gate round: <n>
Start snapshot: <taken at the start of step 0>
Reviewer: <command and settings file, with the sha256 values from the 0-ready ledger row>
Later ready runs: none | <0-ready-<k>: why the command or settings changed — approved by the user on <date>>
Reviewer runs: <rows in reviews/goldfish-runs.tsv, header excluded>
Approved snapshot: <the last passing reviewed snapshot, at gate close>
Result so far: in progress | STOPPED (<reason>) | VERIFIED | PARTIAL | FAILED

## Task snapshots
> One row per attempt (T3, then T3.2 after a restart).
| Task | Task base | Red snapshot (red gate close or red re-gate) | Task end (build gate close) | Paused snapshot |
|---|---|---|---|---|

## Approved snapshots
> In order, one line per gate close or pause (label, tab, snapshot): passed to the done record as `--chain`. The label is the gate stem without its round; a pause line is labelled `pause-T<n>[.<attempt>]` and holds the task base the approved snapshot went back to.
0-rules	<snapshot>
1-spec	<snapshot>

## Gates
> One row per gate run; red and build gates get one row per task, and re-gates get their own row.
| Gate stem | Left side (--base) | Verdict | Rounds | Reviewed snapshot of last pass | Gate report |
|---|---|---|---|---|---|

## Left open
> Findings the user accepted or deferred, minors that wait for another gate, and accepted baseline failures. Copied into done.md only after the requirement audit.
- <finding id> (<gate>): <finding> — <accepted | deferred> by user on <date> | waits for <gate> (a minor only that gate can fix)

## Accepted
> UNVERIFIED assumptions and after-release success criteria the user accepted at the done gate.
- <assumption or SC id> — accepted | not accepted by the user on <date>

## Decisions
- <date>: <decision> — by <user | elephant under DECIDE=…> — <why>

## Paraphrases
- <gate>: <the comprehension report's file name> — matches | differs (<how>) — judged by <the user | the paraphrase-check report's file name, under DECIDE=auto>
```

## spec.md

```markdown
# <Title>

> What and why only. No languages, frameworks, APIs or file names: those belong in plan.md. Write anything not yet known as `[NEEDS CLARIFICATION: <question>]`.

Request: <the user's request, word for word, never edited>

## Goal
<What changes for whom, and why now. 2-4 sentences.>

## Out of scope
- <things a reader might expect that this change will not do>

## Clarifications
- <YYYY-MM-DD> Q: <question> → A: <answer>

## User stories
### Story 1 (P1, core | optional): <short title>
<The user's journey in plain words.>
Why this priority: <reason>
Shown on its own by: <how this story alone can be tested and demonstrated>
Acceptance scenarios (each takes the story's core or optional mark unless it says otherwise):
1. Given <state>, when <action>, then <outcome>

Requirements (each one behavior with a check that passes or fails):
- **R1** (core | optional): <behavior>
  Check: <the test, command or observable result that proves it>
- **R2** (core | optional): ...

### Story 2 (P2): ...

## Edge cases
- <boundary conditions, error paths, recovery>

## Key entities
> Only if data is involved; otherwise delete this section.
- <entity>: <what it represents, its key attributes and relationships, without implementation detail>

## Success criteria
- **SC1**: <measurable outcome, stated without technology, e.g. "a user finishes checkout in under 3 minutes"> — checked locally | after release (<how and when>)

## Assumptions
- <anything taken as true without proof, so reviewers can challenge it>
- UNVERIFIED: <an assumption about a system outside the repository that no reviewer can check, and what would prove it>

## Open questions
- <questions for the user; the spec gate cannot PASS while one blocks a requirement>
```

Ambiguity categories for the clarify scan (mark each clear, partial or missing; ask about the partial and missing ones that change what is built or checked):
functional scope and roles; data and entity lifecycle; user flow, including error, empty and loading states, accessibility and localization; non-functional (performance, scale, reliability, observability, security, privacy, compliance); integrations and their failure modes; edge cases and failure handling; constraints and trade-offs; terminology; completion signals (testable acceptance); unquantified words and leftover TODOs.

## plan.md

```markdown
# Plan: <Title>

## Technical context
- Language and version: <…>
- Main dependencies: <…>
- Storage: <… or not applicable>
- Testing: <frameworks and how tests run>
- Target platform: <…>
- Performance goals: <… or none stated>
- Constraints: <…>
- Scale: <expected sizes and load>

## Research
> One entry per unknown the plan had to resolve.
- <question>: decided <decision> because <reason>; also considered <alternatives>

## Approach
<How, in a short paragraph.>

## Alternatives considered
- <alternative> — rejected because <reason>

## Design
- Data structures: <structure> for <data>, because <access pattern>; expected size <n>
- Patterns: <pattern> to solve <named problem>, or "none"
- Boundaries: <modules and what each owns; where pure logic is kept apart from I/O>
- Errors: <how failures are detected, reported and recovered>
- Data model: <entities as stored, fields, constraints and state changes; or "no data changes">
- Contracts: <interfaces the change adds or changes (API, CLI, events, file formats) with their inputs, outputs and errors; or "none">
- Suppressions: <any line-scoped checker suppression, where and why the checker is wrong; or "none">

## Quickstart
<The steps that show the change working end to end on a local copy, and what you should see.>

## Files
| File | Change | Requirement |
|---|---|---|

## Existing code reused
- <path:symbol, or library — what it gives us>

## Lifecycle checklist
> Cover each item, or write "not applicable" and why.
- Requirements: <how each requirement traces to tasks and test cases>
- Design: <see Design and Alternatives above>
- Security: <authentication and authorization, input validation, secrets, dependencies, privacy>
- Data: <migrations and how to reverse them, backward compatibility of APIs and stored data>
- Observability: <logs, metrics or traces for the new behavior and its failures>
- Performance: <expected load and sizes, stated limits>
- Rollout and rollback: <how it ships, how to undo it>
- Documentation: <which docs change, as which tasks>
- Version control: <branch and commit approach, per the project's rules>
- Quality gates: <the RULES.md commands that apply, and any baseline failures>

## Risks
- <risk> — <how the plan handles it>

## Unverified
- UNVERIFIED: <an assumption the plan relies on about a system outside the repository, and what would prove it> | none

## Rules check
> Checked before and after the design.
- Rule <n>: kept | needs exception (<why, the simpler alternative rejected and why, and the user's approval>)
```

## test-plan.md

```markdown
# Test plan: <Title>

## Part A: risk sweep (once for the whole change)
| Category or type | Applies to | Not applicable because |
|---|---|---|
| Main path | R1, R2 | |
| Boundaries | R1 | |
| Invalid input | R1 | |
| Empty and large | | <reason> |
| Failure of what it depends on | R2 | |
| State and order | | <reason> |
| Permissions and security | R2 | |
| Existing data and upgrades | | <reason> |
| Time and locale | | <reason> |
| Accessibility | | <reason> |
| Regression | | <reason> |
| Characterization | R2 | |
| Unit | R1, R2 | |
| Integration | R2 | |
| Contract or API | | <reason> |
| Component | | <reason> |
| End-to-end | | <reason> |
| Property-based | R1 | |
| Visual or accessibility checks | | <reason> |
| Policy and plan checks | | <reason> |
| Performance | | <reason> |
| Security | R2 | |

## Part B: cases per requirement

### R1: <requirement, short>
| ID | Type | Category | Input / setup | Expected result |
|---|---|---|---|---|
| R1-C1 | unit | main path | <…> | <specific, assertable result> |
| R1-C2 | property | boundaries | <…> | <…> |

### R2: ...

### Acceptance scenarios and success criteria
| Scenario or criterion | Test case IDs or measurement step |
|---|---|
| S1.1 (story 1, scenario 1) | <IDs> |
| SC1 (checked locally) | <IDs, or the quickstart step that measures it> |
| SC2 (after release) | <how and when it will be checked; not a done.md row> |

### Characterization
> Behavior the change could affect that no existing test pins. Existing tests that already pin it are cited instead.
| ID | Covers | Input / setup | Expected (today's) result |
|---|---|---|---|
- Already pinned by: <existing test names>

## Part C: existing tests changed
| Existing test | Requirement | Change |
|---|---|---|
| <path::test name> | R2 | <asserts new behavior X instead of Y | deleted, behavior removed> |

## Mutation scope
- Production files and lines expected to change, by task: <T1: paths; T2: paths>
- Added during build to kill survivors: <IDs and the task that added them>
```

## tasks.md

```markdown
# Tasks: <Title>

> Listed in dependency order: every task comes after the tasks it depends on. Each task is one behavior with all of its cases, about 150 changed production lines or fewer, and leaves the code building with tests passing against the baseline.

> Order: shared foundation first, then each story in priority order, so the P1 story works on its own before the P2 story starts.

- **T1**: <what>
  Story: <n> (P<n>)
  Covers: <requirement IDs>
  Tests first: <test case IDs> (characterization: <CH IDs> | none)
  Existing tests changed: none | <names from test plan Part C>
  Production files: <paths>
  Depends on: none | T<n>
  Done when: the listed tests pass, no new failures against the baseline, every mutant on changed lines is killed or validly claimed, and (for a story's last task) the story's acceptance scenarios pass
- **T2**: ...

## Coverage
| Requirement | Tasks | Test cases |
|---|---|---|

## Dependency order
| Task | Depends on | Production files | Changed lines (estimate) |
|---|---|---|---|
```

## SIZE=S spec.md

```markdown
# <Title>
Request: <exact user request, including any technical names>
Goal: <who benefits, what exists today and why change it>
Out of scope: <limits>

## Clarifications
<dated questions and answers or none>

## Stories
### Story 1 (P1, core | optional): <user and outcome; priority reason; how to demonstrate independently>
- S1.1: Given <state>, when <action>, then <observable result>
- R1 (core | optional): <one behavior, including edge and error cases>. Check: <decisive input and expected result or scenario ID>
> Keep one truth per rule. State the actual goal, not incidental implementation, benchmark or test-tool choices. Exceptions to the input domain need a reason or an explicit user constraint.
> Repeat as needed. Define entities and terms where used. No implementation choices outside Request.

## Success criteria
- SC1 (core | optional): <measurable outcome> — checked locally | after release (<how and when>)
> A qualitative constraint can have a pass/fail invariant. State what must remain true, not a new numerical product promise. Put test workloads, tolerances and measurement methods in the plan and cases; preserve any actual user limits.

## Assumptions
<scope of inputs and assumptions; mark unproved external ones UNVERIFIED; none if empty>

## Open questions
<blocking questions marked [NEEDS CLARIFICATION: …] or none>
```

## SIZE=S plan.md

```markdown
# Plan: <Title>
Context: <language/version, dependencies, storage, testing, platform, scale, performance goals and constraints>
Research: <each unknown, decision, reason and alternative, or no unknowns>

## Design
<approach, data structures and access, patterns if used, boundaries, model and contracts including errors and edge cases, files and existing symbols reused. Refer to spec IDs, not undefined task or case IDs.>
Alternative: <one real option and why rejected>
Quickstart: <exact local steps and expected output>
Suppressions: <none or checker and justification>

## Lifecycle
<applicable checks and risks with mitigations, including how to undo the change. Group remaining section 7 items by reason under “Not applicable”. References to other sections count.>
Unverified: <UNVERIFIED assumptions or none>
Rules check: <before and after design; exceptions and approvals or none>
```

## SIZE=S tasks.md

```markdown
# Tasks: <Title>
- **T1**: <one coherent behavior> — Story <n> (P<n>)
  Covers: <requirement IDs and acceptance scenarios run at story end>
  Tests first: <test IDs or ranges; cite characterization and already covered cases>
  Existing tests changed: none | <Part C entries>
  Production files: <paths and estimated changed lines>
  Depends on: none | <prior IDs>
  Done when: the listed tests pass, no new failures against the baseline, every mutant on changed lines is killed or validly claimed, and (for a story's last task) the story's acceptance scenarios pass
> Repeat in execution order. These fields are the coverage and dependency record; no separate tables. Explain an inseparable task over the size guide.
```

## SIZE=S test-plan.md

```markdown
# Test plan: <Title>
## Part A: risk sweep
<applicable section 2 categories/types by R ID. Group all others by reason under “Not applicable”.>

## Part B: cases
| ID | Covers (R, S and SC IDs) | Type and category | Input and expected result |
|---|---|---|---|
| R1-C1 | R1, S1.1, SC1 | <type, categories> | <input → observable result> |
> One case can cover several IDs. Group related examples as named subcases with exact inputs/results. Cite existing characterization tests, or give new ones IDs. Include measurement steps and how and when to check any after-release criteria.

## Part C: existing tests changed
<path, test, reason by R ID, change and approval if required, or none>

## Mutation scope
<task IDs and changed production paths/logic to mutate>
Added during build: <test IDs by task or none>
```

## done.md

Written in two parts. Before every audit, done.md holds only the requirement table without results, so audit reviewers see no earlier findings. Add the results and the other sections after the audit. The table has one row per requirement (R), acceptance scenario (S<story>.<n>) and success criterion checked locally (SC); a scenario takes its story's mark unless spec.md marks it otherwise, and a success criterion is core unless spec.md marks it optional. Success criteria checked after release are listed apart. Everywhere in the done steps, "requirement" means any row.

```markdown
# Done: <Title>

| Requirement | Core? | Task | Expected proof | Reviewer result | Reviewer evidence |
|---|---|---|---|---|---|
| R1 | core | T1 | R1-C1, R1-C2 | (after audit) passed / failed / not shown | (after audit) copied word for word from the worst report |

> Everything below is added after the requirement audit.

Verdict: VERIFIED | PARTIAL | FAILED
> By rule: VERIFIED if every row passed, no core row rests on an UNVERIFIED assumption the user has not accepted, and build and tests show no new failures against the baseline; FAILED if a core row failed or was not shown, or build or tests have new failures; otherwise PARTIAL.

## Build and tests
<results from the audit reports, worst across reports, compared with the baseline>

## Mutation
<per task: score on changed lines, survivors and how each was resolved, from the build gate reports>

## Left open
- <copied from status.md "Left open", plus requirements not passed, with the gate and reason>

## Unverified
- <each UNVERIFIED assumption from spec.md and plan.md, the rows that rely on it, whether the user accepted it (status.md "Accepted"), and what would prove it>

## After release
- <each success criterion checked after release, how and when, and whether the user accepted it (status.md "Accepted")>
```
