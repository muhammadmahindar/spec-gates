# spec-gates

A Claude Code skill for spec-driven, test-driven changes in which an isolated reviewer checks every step and every fix.

It combines two ideas:

- **[Spec Kit](https://github.com/github/spec-kit)**: work moves through written artifacts (rules, spec, clarifications, plan, tasks) before any code, and the result is checked against the spec at the end.
- **[Elephant-Goldfish Model](https://github.com/google/elephant-goldfish-model)**: the agent that holds the context (the elephant) writes; reviewers with no history (goldfish) review. A reviewer that never saw the conversation reads gaps the author reads as filled.

On top of those, it requires test-driven development, a risk-based test plan, mutation testing on changed lines, small tasks in dependency order, no hacks, and no comments in the code it writes.

## How it works

| Step | The agent writes | A fresh reviewer checks |
|---|---|---|
| 0. Rules and setup | `RULES.md`, `goldfish.conf`, baseline outputs | rules-check |
| 1. Spec and clarify | `spec.md`, the user's answers | spec-comprehension, scope, clarity, assumptions |
| 2. Plan | `plan.md` | plan-comprehension, code-fit, rules, risk, design |
| 3. Tasks and test plan | `tasks.md`, `test-plan.md` | coverage, order, test-plan, consistency |
| 4a. Red (per task) | failing tests | test-first, test-quality |
| 4b. Green and refactor (per task) | code | correctness, tests-and-mutation, side-effects, design-and-hacks |
| 5. Done | drift fixes, `done.md` | drift, requirement-audit, then done-table, done-findings, done-runs, done-tasks |

Every fix gets a re-check (a drift or audit fix is checked by the next drift or audit gate, whose fresh reviewers must not raise it again), and a gate closes only on a round where fresh reviewers, who know nothing of earlier findings, leave no blocker or major open (minors never block): two such rounds in a row for the spec, plan and combined gates, one elsewhere (`CLEAN_ROUNDS=2` asks for two everywhere, as Elephant-Goldfish does). A build gate also needs every clause of the task's done-when to hold, surviving mutants included. The drift and requirement-audit gates have one round each and their own close rules: a drift gate passes when it leaves no blocker or major open, and the audit closes once every row has a result. The main agent cannot dismiss or downgrade a finding, and the final verdict (VERIFIED, PARTIAL or FAILED) follows a fixed rule from the reviewers' results.

For a new offline test-first change, `scripts/engine.py` drives the gates. The builder supplies project rules, one structured design, the tests, code and mutation edits. The engine renders the four planning files, captures real check output, runs blind reviews, records approvals, rechecks fixes and assembles the final proof. It never equates a successful reviewer process with a passing gate. Use `verify` for a final success exit code. Pre-engine changes and exceptional cases keep the [earlier workflow](references/legacy.md). Do not mix their artifacts.

Build reviewers can discover an apparently equivalent mutant that was not in the builder's claims. That blocks closure. Before the round ends the author can submit one supplement for a fresh, independent `claim-check` on the identical snapshot. A check must reproduce the edit and prove the classification. It cannot waive a finding, change a test, approve a code change or replace the full build review.

Reviewers run through `scripts/goldfish.sh`, never as in-conversation subagents. Each reviewer is a separate `claude -p --bare` process:
- It runs in a disposable git copy of a recorded snapshot.
- It gets a clean environment and a fixed brief.
- It sees no review history, and the diffs it reads are made by the script from recorded snapshots.
- Its setup, model and timeout come from `specs/goldfish.conf` in the snapshot it reviews, not from the call. Setup runs in the same clean environment, inside the same timeout.
- Its report is written to disk unedited under `specs/<change>/reviews/`, and only if it ends with `END OF REVIEW`, so an answer cut short never counts as a review. The brief and inputs are copied and hashed before the reviewer starts, and checked again after it exits.
- A ledger records every run with the hashes of its report, brief, inputs, config, environment, command and settings, and of the ledger before the row, so an edited or removed earlier row shows. No review runs until a ready run in the same ledger has proved the reviewer command and settings. The launcher requires the fixed `brief.py --ready` prompt with `--no-setup` and no base, diffs, chain or input files. The two nonblank reply lines must be exactly `ready` and `END OF REVIEW`, in that order; a refusal ending in the marker is not enough.

`scripts/snap.sh` records snapshots of the working tree without commits, so the main agent never chooses what a reviewer sees. It keeps each snapshot under `refs/spec-gates/` so `git gc` does not prune it; `snap.sh release` drops them when a change's records are no longer needed.

## Requirements

- git 2.31 or newer, bash 3.2 or newer, `sha256sum` or `shasum`, Python 3.8 or newer (standard library only) for `scripts/brief.py`
- Claude Code (`claude` on PATH). The ledger checks that every review used the same reviewer binary, so set `DISABLE_AUTOUPDATER=1` for the length of a change, or expect a new ready run after each update.
- For reviewers: `--bare` mode reads no OAuth login. Set `ANTHROPIC_API_KEY`, point `GOLDFISH_SETTINGS` at a settings file with an `apiKeyHelper`, use a third-party provider (Bedrock, Vertex), or set `GOLDFISH_CMD` to a wrapper that supplies credentials.
- A mutation testing tool for your language is recommended (Stryker, mutmut, cargo-mutants, PIT, and others). Without one, reviewers mutate by hand.

## Install

Copy `SKILL.md`, `references/` and `scripts/` together into `~/.claude/skills/spec-gates` (personal) or `.claude/skills/spec-gates` in a repository (project). The projects and test toolchains under `evals/` are for benchmarking only. They are not required by projects that use the skill.

## Use

Ask for it by name or by kind of work, for example "build the CSV export with spec-gates" or "do this spec-first with goldfish review". Options go in the request: `SIZE=S|M|L`, `DECIDE=mixed|user|auto`, `MAX_ROUNDS=<n>`, `CLEAN_ROUNDS=<n>`, `MAX_PARALLEL=<n>`, `DIR=<folder for specs, default specs>`.

Each run costs many reviewer processes. It suits changes where correctness matters more than speed. It does not suit one-line edits.

## Local engine

**Readiness:** supervised use for S. M and L are experimental, not approved production workflows. The [scale trials](evals/scale-results.md) exercised all four larger scenarios and exposed unresolved live completion issues.

For an offline, test-first change in a trusted Git checkout, the builder runs `scripts/engine.py init --size S|M|L` with the change name and inputs described in [SKILL.md](SKILL.md), then `run`. `status` reads the durable checkpoint and `verify` succeeds only for an intact final VERIFIED result. Do not run profile commands on an untrusted checkout. The engine needs Python 3.8+ on macOS or Linux; project tests use the project's own tools.

| Size | Intended scope | Clean one-task auto launches | Final readers |
|---|---|---:|---:|
| S | One or two local behaviors | 17 | 1 |
| M | Multiple components, offline plans or reversible migrations | 22 | 2 |
| L | Wide workspace or service contracts, separate reader per lens | 44 | 4 |

These counts include readiness and the two default clean planning rounds, not retries, claim checks or fixes. M and L require `proofs` in the project profile: named, noninteractive local commands. Assign at least one to every task and cover every command. The engine runs assigned checks on fresh copies at build, then the full set again at audit; a nonzero exit or empty output stops the gate. Choose meaningful assertions: for example populated rollback tests, downstream consumers, a local plan with prohibited changes rejected, or a real retry after a lost reply. A passing command alone is not a semantic judgment. Do not use commands that touch shared databases, remote backends or deployment targets.

For M and L, `run` accepts `--batch 4` to limit each invocation to four new reviewer launches, including retries. `CONTINUE` is a checkpoint, not a gate verdict. Run the same command again on the unchanged tree. No previous reports are deleted and completed reviewers are not launched again. Use background execution for slow commands; a batch limits launches, not wall time. Never remove interrupted reports to force a pass.

The engine keeps its authoritative state in a repository-local Git ref under `refs/spec-gates-engine/`, and the reviewed trees under `refs/spec-gates/`. It does not create commits, change branches or stage the user's files. Each change has its own `status.md`, generated artifacts, command outputs and raw receipts. Keep the same checkout, skill version and reviewer configuration through a change. A fresh clone does not inherit those local refs. Do not release snapshots while evidence still needs to be checked.

`specs/project.json` describes the project's commands, rules, sources and mutation sample. The next change can reuse an approved policy. Reuse of **baseline evidence** additionally requires unchanged non-spec files, workflow, reviewer environment, policy, recorded version output, source snapshot and intact evidence. A missing version command or accepted baseline exception means a new baseline. Even on reuse the rules reviewer runs again. A newly encountered existing profile, or a changed approved profile, pauses for an owner decision. Never put secrets in profiles, commands, requests, reports or test data.

The engine is conservative: a changed kit, contradictory records, unresolved decision, unusable review or blocker at the final gates can require a stop rather than automatic repair. Reviewers still make semantic judgments. The tool records an explicit decision against an exact question and snapshot; it cannot authenticate who typed it. The full legacy path remains available for large or unusual projects and changes that cannot use the local engine.

## Isolation limits

Reviewers inherit no conversation, memory, CLAUDE.md, hooks or plugins, and work in a copy that holds no earlier reviews. Their tools are not confined by the operating system: a reviewer gets your HOME, so it could read other folders, earlier session transcripts under `~/.claude`, or list processes, as your user. The brief tells it not to; nothing stops it. For hard isolation, set `GOLDFISH_CMD` to a sandboxed or containerized wrapper.

The threat model is mistakes, not a hostile agent. The snapshots, script-made diffs, ledger and final done-record review catch an agent that slips from the process and make a deliberate departure visible; they do not stop a main agent that is determined to cheat, since it runs as the same user and could rewrite the files the checks read.

## Files

- `SKILL.md`: the workflow the agent follows
- `references/engineering-standards.md`: test-driven development, test plan, mutation testing, forbidden fixes, design, lifecycle checklist, task size, no comments, baselines
- `references/reviewer-briefs.md`: the brief template, the inputs for each gate, and every lens
- `references/templates.md`: RULES.md, goldfish.conf, status.md, spec.md, plan.md, test-plan.md, tasks.md, done.md
- `scripts/snap.sh`, `scripts/goldfish.sh`: snapshots and isolated reviewers
- `scripts/engine.py`, `scripts/engine_files.py`, `scripts/engine_review.py`: the local workflow engine, project checks and receipt validation
- `references/engine-review.md`: the engine's reviewer contracts; `references/legacy.md` covers exceptional and older workflows
- `scripts/brief.py`: prepares the ready check and legacy briefs
- `scripts/combined.py`: one legacy small planning round, including independent re-checks. Its report index is never a PASS. `python3 -m unittest discover -s tests -v` checks both workflows with stub reviewers, offline.
- `tests/run.sh`: tests for the snapshot, reviewer and brief scripts (`bash tests/run.sh`; no network, stub reviewer); `.github/workflows/test.yml` runs them with shellcheck on Linux and macOS, and on macOS's bash 3.2. The workflow expects this folder to be the repository root.

## How it was tested

Besides the script tests, the skill was run end to end on a small Go library (a function that formats money amounts, two tasks, SIZE=S, DECIDE=auto): rules, a combined spec-plan-tasks gate over five rounds, red and build gates for both tasks with hand mutation testing, drift, requirement audit and a first round of the done record, 40 reviewer runs in all. That round failed on shortcuts the main agent had taken, and the trial stopped there, before the done record closed. A planted-flaw benchmark (16 reviewers on clean and deliberately flawed specs and code) found all 15 planted flaws at major or blocker, with no blockers on the clean inputs. The changes the trial led to are listed in the changelog.

## Evaluating the skill

See the [multi-component evaluation](evals/scale-results.md) for the status and limits of the M/L workflows, and [small-change engine results](evals/engine-results.md) for the successful S trials. For the three-way builder comparison, private acceptance checks, common mutants, gate evidence and trigger tests, see [whole-build evaluations](evals/README.md). The [convergence comparison](evals/convergence.md) tracks review time, actual red tests and gate closure separately.

### Requirement audit

[First comparison and limitations](evals/results.md).

`python3 evals/audit.py` checks both fixture sets offline. Each requirement has a working and a broken implementation. The project's tests pass on both; a separate probe outside the reviewer's copy distinguishes them. `python3 -m unittest discover -s evals` tests the scorer. Neither starts a model.

For a live comparison, run from the repository root with a clean baseline in HEAD and the candidate in your working tree. Run only the baseline first if you have not made a change yet. Each command with `--live` starts two ready checks and two isolated audit reviewers using your configured launcher. It needs a new output directory and may incur model charges. Use only trusted skill copies; the harness executes their scripts.

```sh
trial=$(mktemp -d)
mkdir "$trial/original"
git archive HEAD scripts references SKILL.md | tar -x -C "$trial/original"
python3 evals/audit.py --skill "$trial/original" --live "$trial/before"
python3 evals/audit.py --live "$trial/after"
```

Each run saves `score.json` and both synthetic repositories with raw briefs, logs and reports. A nonzero exit means a mismatch or a run error. Compare correct `failed` calls on broken code and correct `passed` calls on controls separately. `not shown` is a miss on these decidable cases. The scorer expects a `Row | Result | Evidence` table. Missing, ambiguous or duplicate results get no credit; extra IDs fail the run even if the assigned rows are all correct. Read the evidence too: the scorer checks table labels, not the quality of the reasoning. Repeat to see variation. Only after choosing a candidate, repeat both live commands with `--suite holdout` and new output paths. Don't tune against those results; use new cases next time. This evaluates one gate, not skill triggering, the builder or a completed change.

## Safety

The skill never pushes, deploys, releases, or touches real systems, shared databases or paid APIs. Mutation testing runs locally; adding it to CI is left to you.
