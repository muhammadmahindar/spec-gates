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

Reviewers run through `scripts/goldfish.sh`, never as in-conversation subagents. Each reviewer is a separate `claude -p --bare` process:
- It runs in a disposable git copy of a recorded snapshot.
- It gets a clean environment and a fixed brief.
- It sees no review history, and the diffs it reads are made by the script from recorded snapshots.
- Its setup, model and timeout come from `specs/goldfish.conf` in the snapshot it reviews, not from the call. Setup runs in the same clean environment, inside the same timeout.
- Its report is written to disk unedited under `specs/<change>/reviews/`, and only if it ends with `END OF REVIEW`, so an answer cut short never counts as a review. The brief and inputs are copied and hashed before the reviewer starts, and checked again after it exits.
- A ledger records every run with the hashes of its report, brief, inputs, config, environment, command and settings, and of the ledger before the row, so an edited or removed earlier row shows. No review runs until a ready run in the same ledger has proved the reviewer command and settings.

`scripts/snap.sh` records snapshots of the working tree without commits, so the main agent never chooses what a reviewer sees. It keeps each snapshot under `refs/spec-gates/` so `git gc` does not prune it; `snap.sh release` drops them when a change's records are no longer needed.

## Requirements

- git 2.31 or newer, bash 3.2 or newer, `sha256sum` or `shasum`, Python 3.8 or newer (standard library only) for `scripts/brief.py`
- Claude Code (`claude` on PATH). The ledger checks that every review used the same reviewer binary, so set `DISABLE_AUTOUPDATER=1` for the length of a change, or expect a new ready run after each update.
- For reviewers: `--bare` mode reads no OAuth login. Set `ANTHROPIC_API_KEY`, point `GOLDFISH_SETTINGS` at a settings file with an `apiKeyHelper`, use a third-party provider (Bedrock, Vertex), or set `GOLDFISH_CMD` to a wrapper that supplies credentials.
- A mutation testing tool for your language is recommended (Stryker, mutmut, cargo-mutants, PIT, and others). Without one, reviewers mutate by hand.

## Install

Copy this folder to `~/.claude/skills/spec-gates` (personal) or `.claude/skills/spec-gates` in a repository (project).

## Use

Ask for it by name or by kind of work, for example "build the CSV export with spec-gates" or "do this spec-first with goldfish review". Options go in the request: `SIZE=S|M|L`, `DECIDE=mixed|user|auto`, `MAX_ROUNDS=<n>`, `CLEAN_ROUNDS=<n>`, `MAX_PARALLEL=<n>`, `DIR=<folder for specs, default specs>`.

Each run costs many reviewer processes. It suits changes where correctness matters more than speed. It does not suit one-line edits.

## Isolation limits

Reviewers inherit no conversation, memory, CLAUDE.md, hooks or plugins, and work in a copy that holds no earlier reviews. Their tools are not confined by the operating system: a reviewer gets your HOME, so it could read other folders, earlier session transcripts under `~/.claude`, or list processes, as your user. The brief tells it not to; nothing stops it. For hard isolation, set `GOLDFISH_CMD` to a sandboxed or containerized wrapper.

The threat model is mistakes, not a hostile agent. The snapshots, script-made diffs, ledger and final done-record review catch an agent that slips from the process and make a deliberate departure visible; they do not stop a main agent that is determined to cheat, since it runs as the same user and could rewrite the files the checks read.

## Files

- `SKILL.md`: the workflow the agent follows
- `references/engineering-standards.md`: test-driven development, test plan, mutation testing, forbidden fixes, design, lifecycle checklist, task size, no comments, baselines
- `references/reviewer-briefs.md`: the brief template, the inputs for each gate, and every lens
- `references/templates.md`: RULES.md, goldfish.conf, status.md, spec.md, plan.md, test-plan.md, tasks.md, done.md
- `scripts/snap.sh`, `scripts/goldfish.sh`: snapshots and isolated reviewers
- `scripts/brief.py`: writes each reviewer brief from the reference files, so briefs follow the template word for word
- `tests/run.sh`: tests for the three scripts (`bash tests/run.sh`; no network, stub reviewer); `.github/workflows/test.yml` runs them with shellcheck on Linux and macOS, and on macOS's bash 3.2. The workflow expects this folder to be the repository root.

## How it was tested

Besides the script tests, the skill was run end to end on a small Go library (a function that formats money amounts, two tasks, SIZE=S, DECIDE=auto): rules, a combined spec-plan-tasks gate over five rounds, red and build gates for both tasks with hand mutation testing, drift, requirement audit and a first round of the done record, 40 reviewer runs in all. That round failed on shortcuts the main agent had taken, and the trial stopped there, before the done record closed. A planted-flaw benchmark (16 reviewers on clean and deliberately flawed specs and code) found all 15 planted flaws at major or blocker, with no blockers on the clean inputs. The changes the trial led to are listed in the changelog.

## Safety

The skill never pushes, deploys, releases, or touches real systems, shared databases or paid APIs. Mutation testing runs locally; adding it to CI is left to you.
