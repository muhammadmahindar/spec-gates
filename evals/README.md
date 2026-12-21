# Comparing whole builds

[Multi-component results](scale-results.md) · [Small-change engine results](engine-results.md) · [First cross-project results and limits](build-results.md) · [Convergence comparison](convergence.md)

Use the same request, seed repository, model launcher, settings and grading rules for every arm. A working feature, good tests and a closed final gate are separate outcomes. A correct stop for user input is not a completed feature or a broken implementation.

## Offline checks

Python is the runner, not the required project language. From the repository root, run `python3 -m unittest discover -s evals -v` and `python3 evals/audit.py`. Neither calls a model. The tests check known good and broken programs. The native checks need Node 24 with `tsc` and Go 1.22 or newer with `gofmt`; check for skipped tests before comparing those stacks. For the separate single-gate experiment see [the audit results](results.md).

| Task | Project and native checks | What changes |
|---|---|---|
| `split` | Python, unittest | Adds an exact proportional split. A weakness in an unrelated existing test can require an owner decision. |
| `split-clean` | Python, unittest | Same task with one additional assertion in that existing test. Not an independent task. |
| `gaps` | Python, unittest | Adds interval logic over sparse, overlapping and empty bookings. |
| `totals` | TypeScript package, `tsc` and Node's test runner | Fixes collisions between distinct pairs through a public function and an existing caller. |
| `stream` | Go module, `go build`, `go vet`, `gofmt` and `go test -count=1` | Adds an I/O API with chunk boundaries, long lines and partial results on errors. |
| `repeat` | Separate Go package and external tests | Checks first-repeat ordering, exact byte strings, nonmutation and large input. |
| `latest` | Separate TypeScript library with Node tests | Checks revision selection, ties, exact keys, stable order and object identity. |
| `migration` (M) | SQLite 3.37+ on temporary files | Tests a populated upgrade, old clients, constraints, down/up and rollback after injected failures. |
| `infra` (M) | Installed OpenTofu, built-in resources only | Runs validate, format and local plan checks on desired addresses and rejected inputs. No apply. |
| `workspace` (L) | Node 24, 132 generated workspace packages | Exercises two ordered tasks, shared API, consumers and regressions across a large import graph. |
| `services` (L) | Three independent processes over private pipes, SQLite | Exercises durable deduplication, error handling, interrupted commits and lost replies. |

Use each project's own commands. Before changing the shared instructions, freeze the candidate and reserve at least one entire project from another stack for a transfer check. Distinguish earlier bugs found, correct user stops, gate closure, code correctness, test strength and cost. Reject a proposed general improvement if it only improves the development project or loses another stack's behavior. Move stack-specific commands into project rules rather than adding mandatory tools to the shared skill.

The multi-file tasks use the workspace or stack's actual test commands. `migration` needs Python with SQLite 3.37+, `infra` needs the installed `tofu` command with built-in `terraform_data` support, `services` uses Python multiprocessing and SQLite, and `workspace` needs Node 24. Check for skipped suites; these tests do not install tools. The infrastructure exercise never calls apply or a cloud provider. The services use three separate child processes communicating over private pipes, not a running network.

For larger projects, `scenarios.py` overlays every declared source and test path. `workspace` generates 128 legacy consumers on top of two shared packages and two apps. It tests graph breadth, not one particular production build system. The live trials compare actual behavior and test quality separately from whether the workflow can close. A failed red review, owner stop or timeout remains an incomplete run even if the implementation happens to pass hidden tests.

## Live trials

These are opt-in. They use the configured `claude` launcher and can consume substantial model time. A clean one-task auto run needs at least 17, 22 or 44 launches for S, M or L, including readiness. A trial allows 40 minutes for the builder by default and up to 40, 48 or 72 launches through its reviewer wrapper respectively. The wrapper reads the trial deadline independently, including if a tool starts it in another process group, and refuses launches after the builder closes. These are trial cutoffs, not a dollar budget or a limit on unrelated processes. Inspect model costs before running a batch. Use trusted skills and a disposable machine or sandbox: the builder has Bash, not an OS sandbox. The grader executes submitted code and tests using the corresponding toolchain. Do not grade arbitrary repositories.

For a baseline in Git and an uncommitted candidate, use this from the repository root. The output directory for each trial must be new. Set `task` to any task from the table. Keep the next task out of tuning; the published examples are no longer blind for future changes.

```sh
trial=$(mktemp -d)
mkdir "$trial/original"
git archive HEAD scripts references SKILL.md | tar -x -C "$trial/original"
task=split-clean
python3 -B evals/trial.py --task "$task" --live "$trial/plain"
python3 -B evals/trial.py --task "$task" --skill "$trial/original" --live "$trial/original-build"
python3 -B evals/trial.py --task "$task" --skill . --live "$trial/revised-build"
python3 -B evals/grade.py "$trial/plain" "$trial/original-build" "$trial/revised-build"
```

- `jobs.py` holds the original Python cases. `native.py` describes the single-file TypeScript and Go tasks. `scenarios.py` supports multi-file projects, including generated workspaces. Only the starter files are copied into a builder's repository. Where present, `request.md` supplies the request; the sibling reference and private checks stay outside the project.
- `trial.py` starts a fresh Git directory and builder. Compare `seed_tree` across arms and `skill_sha256` across repetitions. Older trials without these fields return null. `--bare` and `--disable-slash-commands` keep automatic skill choice out of this comparison. The plain builder gets no skill. Each skill arm gets only its frozen `SKILL.md`, `references/` and `scripts/` in a separate folder. It uses the task's review size (S by default, M for `migration` and `infra`, L for `workspace` and `services`), `DECIDE=auto` and `MAX_PARALLEL=2`. No agent simulates user approval. The builder gets the project and request, not the hidden cases, grader, other submissions or reference solutions.
- `reviewer.py` is the supplied `GOLDFISH_CMD`. It runs the actual CLI with JSON output instead of text, records usage separately and returns the final text to the launcher. `usage/` is outside the project. CLI list-price estimates are not charges. If `usage.complete` is false, the totals are partial.
- `grade.py` asks the task adapter to run the private checks, the submitted suite, and the original tests against the submission in temporary copies. It separately runs the submitted tests against a common good implementation and one behavioral mutant at a time. The Python adapter overrides the target function, retaining helpers. The Go and TypeScript adapters replace the specified source file. Tests coupled to private implementation details can therefore make the control fail. The multi-file adapter overlays all declared paths on a clean, protected starter. It uses the project test runner and a 45-second command timeout; a successful test process must show that tests actually ran. The package-sized adapters run private cases in separate processes with a 15-second timeout per case. A timeout, invalid run, or failing control is not a kill. If protected starter files change or an unexpected nonignored file appears outside `specs/`, `outside_scope` lists it and the submission is not scored. This measures test strength across implementations; it does not replace the skill's own changed-line mutation testing.
- `reviews.timings` reports seconds from process start to the last planning review before the first failing red replay, the first completed red review whose snapshot replays as failing, and the review backing a recorded final PASS. These are ledger timestamps rounded to seconds, not the time when the agent typed the verdict. Older trials without `started_at` use the original `request.txt` modification time; don't move it without preserving timestamps. Missing milestones are null, not zero. Read the actual failure before crediting a genuine test-first step.
- `reviews` reports the number of ledger rows per stage, checks ledger chaining and report hashes, and reruns the suite at recorded red and build snapshots. M and L trials additionally require the requested size in the status and matching final record hashes, snapshot and base for all two or four required final readers. Inspect the red failure reason and the content of those snapshots before crediting TDD. A `trial.json` file-change sample alone is not proof of what ran. `done_record_pass` checks a recorded final PASS against a successful run, the reviewed snapshot and the hash of `done.md`. It does not certify the reviewer's reasoning. Inspect the raw reports, gate decisions, final product and `response.json` for unresolved findings or user stops. A normal builder exit alone is not a pass.

Keep the output folders private. They contain model replies, command logs, local paths and the raw evidence. Only share reviewed, anonymized summaries.

## Adding a project without tuning the skill to it

1. Write the request, native build and test commands, and a small `seed/` project. Check that its existing suite is green. Pick a new failure mode, not another translation of an existing exercise.
2. Keep a working implementation, executable private checks and deliberately wrong variants **outside** `seed/`. Verify all the checks pass on the control and at least one fails on each variant. Inspect the control for constraints the tests don't prove, such as peak memory and streaming. Evidence that a control is wrong invalidates that comparison; repair it and rerun both arms.
3. Register the task in `PROJECTS` via `jobs.py` or `NATIVE` in `native.py`. Each adapter supplies `request`, `paths` (the submitted files), `seed(folder)`, `suite(files)` for replay and `checks(repo)` for independent grading. The native adapter covers a source and test file with arbitrary read-only supporting files. For larger projects use an adapter that includes every allowed change. Check submitted scope before interpreting a grade. The shared skill and runner do not need language branches.
4. Freeze the prompts and test the candidate and control on a project not used to select the change. Report each stack separately. Keep outputs with the snapshot and the first failed run, not just the best rerun.

For a cheap diagnostic run use `trial.py` with `--skill` and `--baseline-only`. It stops after the first baseline by design. Inspect the project rules, mutation records and actual commands; do not score it as a build. To compare just the final audit on the native tasks, use `python3 -B evals/audit.py --suite totals` or `--suite stream`. Add `--live` and a new directory to run two real reviewers (plus their ready checks). These paired examples isolate the audit when the full builder pauses early.

## Routing, separate from building

```sh
trial=$(mktemp -d)
python3 -B evals/routing.py --suite dev --live "$trial/dev.json"
python3 -B evals/routing.py --suite reserved --live "$trial/reserved.json"
```

Each prompt runs once in a fresh Git project with an isolated CLI configuration, only the Skill tool and the real frontmatter. A marker replaces the body so a successful invocation never starts a build. The scorer requires registration and checks actual tool calls, not mentions. For `offer` cases it also looks for the skill name **without invoking it**. Read the reply to confirm it was an offer, not a passing mention. The restricted tool menu differs from an ordinary interactive session. To compare a different description pass `--skill` pointing at its folder and use fresh output files.
