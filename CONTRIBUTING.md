# Contributing to Spec Gates

The installed skill consists of `SKILL.md`, `scripts/` and `references/`. Keep language-specific build commands in project profiles or synthetic fixtures, not in the shared workflow. Python runs the engine; it is not a requirement on the language of a target project.

## Check a change locally

From the repository root on macOS or Linux:

```sh
shellcheck -x scripts/*.sh tests/run.sh
bash tests/run.sh
python3 -B -m unittest discover -s tests -v
python3 -B -m unittest discover -s evals -v
python3 -B evals/audit.py
```

These commands use local fixtures and reviewer doubles. They do not require a model login or start a paid review. A full run takes several minutes. See the [CI workflow](.github/workflows/test.yml) for the system Bash and temporary-path checks. The [evaluation guide](evals/README.md#offline-checks) lists optional native toolchains. Report skipped checks alongside passes.

- For engine changes, add a regression that fails on the old behavior. Test both the intended transition and an invalid one. Include resume, changed inputs and interrupted work where relevant.
- For review changes, keep blind review separate from rechecks of known findings. Do not turn a malformed response, a failed launch or an owner decision into a pass.
- For grader changes, exercise a working control, a real behavioral fault and a broken test setup. Only the behavioral fault should earn detection credit.
- For documentation, check the install steps in a fresh destination. Keep the README, skill instructions and [changelog](CHANGELOG.md) consistent. Avoid changing the installed files during an active gate.

## What belongs in the repository

| Include | Keep private |
|---|---|
| Reusable tests, synthetic starter projects, reference implementations, graders and reviewed summaries | Trial checkouts, reviewer transcripts, logs, usage records, raw prompts and replies, local paths and real project data |

Use a fresh temporary directory outside this repository for trial output. `/.eval-runs/` and `/evals/runs/` are ignored fallbacks, not a guarantee that a file is safe to publish. Never paste unredacted local evidence into a public issue or pull request. Reproduce a problem with a small synthetic example instead.

Live evaluations are opt-in and may incur model charges. They are not required to contribute. If reporting one, identify the tested revision, workload, review settings and limits. Separate offline controls from real model outcomes and preserve stops, timeouts and unsuccessful attempts in the summary. See [the comparison protocol](evals/README.md#live-trials).

## Before opening a pull request

Explain the behavior change, the regression that demonstrates it and the checks you ran. Inspect the staged file list and diff, including new files and author details. `git diff --cached --check` catches whitespace problems, not private information.
