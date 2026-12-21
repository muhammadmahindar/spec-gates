# Spec Gates

A Claude Code skill for changes where you want to know **which requirements were met and what proved it**. One agent writes the spec, tests and code. Fresh reviewers check each step in disposable Git copies, then check every fix. The final record links each requirement to a task, a test and a review result.

**Start small.** Use this with supervision on a local change you can test offline. Multi-component and large changes are experimental. Even a small change can use more than a dozen reviewer agents. Use ordinary editing for a one-line fix.

[Install](#install) · [First change](#first-change) · [Review depth](#review-depth) · [Resume and verify](#resume-and-verify) · [Evidence and limits](#evidence-and-limits)

## Install

You need macOS or Linux, Git 2.31+, Bash 3.2+, Python 3.8+, `sha256sum` or `shasum`, and a local filesystem with `flock` support. The engine uses the Python standard library. Your project uses its own build and test tools.

Install with the [Skills CLI](https://github.com/vercel-labs/skills) for all your Claude Code projects:

```sh
npx skills add muhammadmahindar/spec-gates -a claude-code -g
```

Omit `-g` for just the current project. Use `/spec-gates` with your request in Claude Code. The skill needs no separate login, API key, settings file, reviewer CLI or setup command.

<details>
<summary>Alternative: install only the runtime files from a trusted clone</summary>

```sh
(
  set -eu
  dest="$HOME/.claude/skills/spec-gates"
  mkdir -p "$HOME/.claude/skills"
  mkdir "$dest"
  git archive HEAD SKILL.md scripts references | tar -xf - -C "$dest"
  python3 -B "$dest/scripts/engine.py" --help
)
```

This stops if the destination already exists. The help check starts no models. For a project-only install, put the same three entries in `.claude/skills/spec-gates/` in the target project. Preserve the executable bits on the shell scripts. **You do not need `evals/` or `tests/` to use the skill.**

</details>

## How reviews use your session

Spec Gates asks Claude Code for [fresh native agents](https://code.claude.com/docs/en/sub-agents). It works the same way whether your session uses a subscription, an API gateway or direct API billing. Claude Code controls the provider and model. **Reviews count toward the usage limits and charges of your existing setup.** A gateway or API session does not switch to a subscription.

The skill does not call a model endpoint itself, start another Claude CLI or change your account settings. If the host cannot run fresh agents, the workflow stops rather than switching providers or skipping reviews. The [opt-in headless benchmarks](evals/README.md#live-trials) are separate and still require a Claude subscription.

## First change

Open Claude Code in a trusted Git project with a working, noninteractive test suite. Try a request with an observable outcome:

```text
/spec-gates SIZE=S DECIDE=mixed Fix CSV export so fields containing commas, quotes or line breaks round-trip through the existing reader. Preserve column order and add regression tests.
```

In `mixed` mode, expect to review the project rules and plan before implementation. The builder keeps the conversation context. A blind reviewer gets a brief, a snapshot and the evidence needed for its assignment, not the builder's explanation of why the change should work.

| Gate | What gets checked |
|---|---|
| Rules and baseline | The project's actual commands, existing failures and whether the tests catch a sample fault. |
| Spec, plan, tasks and test plan | Requirements are testable, dependencies are ordered, and each task can supply its promised evidence. |
| Red, per task | A failing test demonstrates the missing behavior before implementation. |
| Build, per task | The implementation passes the suite. Deliberately changing behavior should make the tests fail. Surviving changes need independent scrutiny. |
| Drift, audit and final record | The diff stays in scope, every requirement has a result, and the record agrees with the reviewed work. |

A `FIX` calls for a correction, a targeted recheck and fresh blind reviews. `APPROVAL` means the owner must answer the exact question. `STOP` is not permission to edit the reviewed work or start over. The builder cannot waive a finding.

## Review depth

Size describes the **change**, not the repository. These are minimum reviewer launches for a clean, one-task `DECIDE=auto` run, including readiness. Fixes, retries and extra claim checks cost more.

| Size | Scope | Default | `CLEAN_ROUNDS=2` |
|---|---|---:|---:|
| S | One or two local behaviors | 17 | 21 |
| M | Multiple components, a reversible migration or an offline infrastructure plan | 22 | 29 |
| L | Broad workspace or service contracts, with separate readers for each review area | 44 | 55 |

- `DECIDE=mixed` is the default. `user` asks at every gate. `auto` handles routine decisions but cannot accept existing failures, change approved policy or decide product trade-offs for you.
- Planning requires two clean rounds by default. `CLEAN_ROUNDS=2` also requires two at rules, red, build and final review. Drift and requirement audit each run once.
- `MAX_ROUNDS=2` allows two fix rounds per repairable gate. Each extension needs an explicit decision. Unchanged submissions are refused; returning to an earlier rejected state stops the gate.
- `MAX_PARALLEL=4` limits concurrent readers, not total launches. `DIR=specs` selects the records folder.

M and L require named release checks in addition to the full suite. See [the input format and examples](SKILL.md#inputs-json-utf-8). The [bounded quality profile](evals/README.md#quality-trials) is for benchmarks. Its three-hour ceiling is **not** a timer on an installed workflow.

## Resume and verify

You can ask `/spec-gates` to resume a change by name. The skill collects the reviewer answers automatically. Keep the same checkout and skill revision until the change closes. The engine pins approvals to exact inputs and keeps checkpoints in local Git refs. A new clone does not contain that state. Do not upgrade the skill mid-change.

The default folder `specs/001-csv-export/` would contain `spec.md`, `plan.md`, `tasks.md`, `test-plan.md`, `status.md`, `reviews/` and eventually `done.md`. You can inspect the result without launching a model, for example from the repository root:

```sh
engine="$HOME/.claude/skills/spec-gates/scripts/session.py"
python3 -I "$engine" status 001-csv-export
python3 -I "$engine" verify 001-csv-export
```

Use the actual change name printed by the engine. For a custom records folder, set `SPEC_DIR` on every call. On `CONTINUE`, repeat the same `run` command without editing anything. [The engine loop](SKILL.md#engine-loop) explains checkpoints, batching and owner decisions.

Only `verify` printing `VERIFIED` **and exiting zero** confirms an intact successful record. A reviewed `done.md` can still say `PARTIAL` or `FAILED`. A missing final review or changed evidence also prevents successful verification.

## Evidence and limits

- An [earlier frozen engine](evals/engine-results.md) completed three supervised small live trials in Python, Go and TypeScript. That is not a guarantee for a new project or a newer revision.
- None of the [four larger live repeats](evals/scale-results.md#matched-live-repeats) reached final verification. The [planning follow-up](evals/planning-results.md) records where the builders stopped.
- The [quality controls](evals/quality-results.md) used scripted reviewers and real project tools. They test the machinery, not live reviewer judgment. `VERIFIED` is evidence about a particular review, not proof that a program has no bugs.

**Isolation is about context, not operating-system permissions.** The driver gives each fresh, non-fork agent a fixed brief, a disposable Git copy and a one-use response path. Native agents can still receive host instructions and run tools as your user. The ledger binds reviews to the local launcher, brief, snapshot and evidence. It cannot authenticate a human, independently attest which model answered or audit the parent session's bill. Project commands execute code, and live reviews can send source and test output to your configured provider. Use a sandbox for untrusted work. Keep raw reviews, command logs and trial directories private. Publishing or deploying is not part of the workflow.

## Project guide

- [Skill instructions](SKILL.md) · [Engineering standards](references/engineering-standards.md) · [Reviewer contracts](references/engine-review.md)
- [Legacy workflow](references/legacy.md) for existing manual changes and work outside the engine's scope. Do not mix workflows mid-change.
- [Contributing and offline tests](CONTRIBUTING.md) · [Evaluation protocol](evals/README.md) · [Changelog](CHANGELOG.md)

Inspired by [GitHub Spec Kit](https://github.com/github/spec-kit) and Google's [Elephant-Goldfish Model](https://github.com/google/elephant-goldfish-model).
