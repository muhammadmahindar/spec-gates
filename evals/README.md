# Evaluating Spec Gates

This directory is for maintainers, not installation. It contains synthetic projects, reference implementations, checks and anonymized findings. The builder sees only the starter and request, not the reference answers or grading probes. These checks are hidden **from the builder**, not secret once published. Use a new project for a blind transfer test.

**Keep raw runs private.** Use a new directory outside the checkout. Never commit trial trees, review transcripts, logs, usage files or real project data. The [offline checks](#offline-checks) start no models. Commands marked `--live` are opt-in and can incur charges.

[Quality controls](quality-results.md) · [Planning convergence](planning-results.md) · [Multi-component results](scale-results.md) · [Small-change engine results](engine-results.md) · [First cross-project results and limits](build-results.md) · [Convergence comparison](convergence.md)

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

These are opt-in maintainer tools, not the interactive skill. The installed skill uses Claude Code's native Agent tool with the session's existing provider and billing. It does not start the benchmark or need a second login.

Headless comparisons instead run `engine.py` directly with a separate, subscription-checked CLI. The CLI on `PATH` must support that preflight. Builder and reviewer prompts consume the plan allowance. Do not enable extra usage or configure API billing for these experiments. The historical reports predate this launch policy; do not assume the same billing or mix results without noting the changed launcher. Live audits and whole builds refuse older kits with a different `goldfish.sh` or `subscription.py`. Use two trusted subscription-compatible revisions for a new comparison. Previously recorded runs can still be graded offline. A clean one-task auto run needs at least 17, 22 or 44 launches for S, M or L, including readiness. A trial allows 40 minutes for the builder by default and up to 40, 48 or 72 launches through its reviewer wrapper respectively. The wrapper reads the trial deadline independently, including if a tool starts it in another process group, and refuses launches after the builder closes. These are trial cutoffs, not a dollar budget or a limit on unrelated processes. Inspect model costs before running a batch. Use trusted skills and a disposable machine or sandbox: the builder has Bash, not an OS sandbox. The grader executes submitted code and tests using the corresponding toolchain. Do not grade arbitrary repositories.

Budget for fixes, not just a clean run. With the default two consecutive clean planning rounds, a two-task L case starts at 50 launches. Each additional adverse planning round costs at least 15 fresh launches plus one targeted recheck. One such round therefore needs at least 66 launches; two need at least 82, more than the trial cap of 72. More affected groups, paraphrases, retries and any other fixes cost extra. Record a budget stop as incomplete, not as a failing implementation. Batching changes where work pauses, not how many reviews are required.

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
- `trial.py` starts a fresh Git directory and builder. Compare `seed_tree` across arms and `skill_sha256` across repetitions. Older trials without these fields return null. `--safe-mode`, `--restricted` and `--disable-slash-commands` keep automatic skill choice out of this comparison. The plain builder gets no skill. Each skill arm gets only its frozen `SKILL.md`, `references/` and `scripts/` in a separate folder. It uses the task's review size (S by default, M for `migration` and `infra`, L for `workspace` and `services`), `DECIDE=auto` and `MAX_PARALLEL=2`. No agent simulates user approval. The builder gets the project and request, not the hidden cases, grader, other submissions or reference solutions.
- `reviewer.py` is the supplied `GOLDFISH_CMD`. It runs the actual CLI with JSON output instead of text, records usage separately and returns the final text to the launcher. `usage/` is outside the project. CLI list-price estimates are not charges. If `usage.complete` is false, the totals are partial.
- `grade.py` asks the task adapter to run the private checks, the submitted suite, and the original tests against the submission in temporary copies. It separately runs the submitted tests against a common good implementation and one behavioral mutant at a time. The Python adapter overrides the target function, retaining helpers. The Go and TypeScript adapters replace the specified source file. Tests coupled to private implementation details can therefore make the control fail. The multi-file adapter overlays all declared paths on a clean, protected starter. It uses the project test runner and a 45-second command timeout; a successful test process must show that tests actually ran. The package-sized adapters run private cases in separate processes with a 15-second timeout per case. A timeout, invalid run, or failing control is not a kill. If protected starter files change or an unexpected nonignored file appears outside `specs/`, `outside_scope` lists it and the submission is not scored. This measures test strength across implementations; it does not replace the skill's own changed-line mutation testing.
- `reviews.timings` reports seconds from process start to the last planning review before the first failing red replay, the first completed red review whose snapshot replays as failing, and the review backing a recorded final PASS. These are ledger timestamps rounded to seconds, not the time when the agent typed the verdict. Older trials without `started_at` use the original `request.txt` modification time; don't move it without preserving timestamps. Missing milestones are null, not zero. Read the actual failure before crediting a genuine test-first step.
- `reviews` reports the number of ledger rows per stage, checks ledger chaining and report hashes, and reruns the suite at recorded red and build snapshots. M and L trials additionally require the requested size in the status and matching final record hashes, snapshot and base for all two or four required final readers. Inspect the red failure reason and the content of those snapshots before crediting TDD. A `trial.json` file-change sample alone is not proof of what ran. `done_record_pass` checks a recorded final PASS against a successful run, the reviewed snapshot and the hash of `done.md`. It does not certify the reviewer's reasoning. Inspect the raw reports, gate decisions, final product and `response.json` for unresolved findings or user stops. A normal builder exit alone is not a pass.

For multi-file projects, `unittest_result.py` runs standard unittest discovery or the selected private case in a separate Python process and records the result outside the checkout. Printed summaries on stdout or stderr are not evidence. For Node, `node_result.mjs` reads the test runner's events directly, so logged text cannot impersonate a result. The reporter excludes skipped and todo cases and distinguishes nested assertions from parent failures. An assertion failure (`failed`) can count toward the red milestone or as a mutation kill. An error, failed fixture or mixed result (`test-error`) cannot. A test file that cannot load is `invalid` (`unrunnable` in a snapshot replay). A bare stub can throw in a valid red test. Check the native diagnostic and source diff, and report that evidence separately rather than changing the test or giving an automatic kill.

`done_record_pass` means the final **record was reviewed**. A reviewer can correctly approve a record whose verdict is FAILED or PARTIAL. For an engine delivery, use the trusted frozen engine for that exact run from the trial repository and require `verify` to return `VERIFIED` with exit 0. Separately check that the expected skill, review size, request, starter and reviewer were used, that the ledger accounts for the launches, and that the independent tests and mutation controls support the result. Do not substitute a newer engine for the original or edit a stopped trial.

Keep the output folders private. They contain model replies, command logs, local paths and the raw evidence. Only share reviewed, anonymized summaries.

## Quality trials

`--profile quality` is a separate, opt-in experiment for the whole-build runner. Do not pool it with `--profile standard` (the default) or silently retry an incomplete standard run with more time. Apply the same profile and timeout to both sides of a new comparison. `--baseline-only` is a standard diagnostic, not a quality build.

| Trial profile | Wall time per builder | Reviewer launches per skill arm | Clean rounds requested |
|---|---:|---:|---|
| `standard` | 40 minutes by default | 40 / 48 / 72 for S / M / L | Skill defaults |
| `quality` | 3 hours maximum | 192 at any size | 2 at rules, planning, each red and build gate, and final record; 1 at drift and audit |

Add `--profile quality` to `trial.py` in a **new** output folder for each arm. `--seconds` can shorten the quality window, which includes checkout setup and final verification. Git setup commands also have a 60-second per-command limit. If setup fails, no builder starts and no product scores are awarded. The plain arm gets the same time limits and unchanged project request, without a skill or reviewers. The skill arm still uses two parallel readers, independent rechecks and a two-fix-round limit per gate. A clean two-task L build now needs at least 67 launches. The last allowed launch can finish. A request beyond the cap stops the quality trial.

The quality runner also stops after 65 minutes without new evidence. That leaves room for a default one-hour reviewer. It watches first-seen contents of declared product and test files, project/design/mutation inputs, observed reviewer starts and results, and engine progress. Touching files or alternating between previously seen contents does not reset the clock. New activity does not prove correctness or extend the wall deadline. A pending decision, engine stop, simulated approval or mismatched engine settings ends a quality skill run. No extension is granted by the harness.

The harness also checks a quality skill run at closure. It compares the kit and observer digests with the ones recorded at preparation, checks the checkpoint and launch count, then runs `verify` from a clean copy of that exact kit against the submitted repository. This last command must exit zero with exactly `VERIFIED` within the remaining wall time (at most 60 seconds for verification). A builder's text or a `FINISHED` flag alone cannot close a run. Check the independent product, test strength and scope scores separately.

`trial.json` and `grade.py` report the selected `profile`, the time limits `limit` and `idle_limit` in seconds, `review_limit`, `stop_reason` and any `cleanup_error`. Older missing fields stay null. `timeout` denotes the wall deadline, not a user stop. A stop, a partial grade or a normal exit is never itself a verified delivery. Multiple ledgers leave the review grade unscored rather than picking a favorable one.

On a stop, the runner marks the trial closed and signals the builder's process group. Cleanup can add a short grace period after the deadline. The observer checks closure independently; the current engine also watches closure for in-flight project commands launched in separate sessions. This requires the supplied environment and a compatible kit. It is not an OS sandbox or a limit on arbitrary detached processes, external spending or the installed skill.

## Adding a project without tuning the skill to it

1. Write the request, native build and test commands, and a small `seed/` project. Check that its existing suite is green. Pick a new failure mode, not another translation of an existing exercise.
2. Keep a working implementation, executable private checks and deliberately wrong variants **outside** `seed/`. Verify all the checks pass on the control and at least one fails on each variant. Inspect the control for constraints the tests don't prove, such as peak memory and streaming. Evidence that a control is wrong invalidates that comparison; repair it and rerun both arms.
3. Register the task in `PROJECTS` via `jobs.py` or `NATIVE` in `native.py`. Each adapter supplies `request`, `paths` (the submitted files), `seed(folder)`, `suite(files)` for replay and `checks(repo)` for independent grading. The native adapter covers a source and test file with arbitrary read-only supporting files. For larger projects use an adapter that includes every allowed change. Check submitted scope before interpreting a grade. The shared skill and runner do not need language branches.
4. Freeze the prompts and test the candidate and control on a project not used to select the change. Report each stack separately. Keep outputs with the snapshot and the first failed run, not just the best rerun.

For a cheap diagnostic run use `trial.py` with `--skill` and `--baseline-only`. It stops after the first baseline by design. Inspect the project rules, mutation records and actual commands; do not score it as a build. To compare just the final audit on the native tasks, use `python3 -B evals/audit.py --suite totals` or `--suite stream`. Add `--live` and a new directory to run two real reviewers (plus their ready checks). These paired examples isolate the audit when the full builder pauses early.

## Requirement audit only

`python3 -B evals/audit.py` checks the working and broken fixture pairs offline. It tests the oracles, not a model. For the [original audit experiment](results.md), the development and reserved fixtures isolate the requirement-by-requirement verdict from the rest of the build.

The following optional **live** example compares a committed skill with uncommitted changes. Each `--live` invocation starts two readiness checks and two reviewers. Run it from the repository root only after deciding to incur that usage:

```sh
trial=$(mktemp -d)
mkdir "$trial/original"
git archive HEAD scripts references SKILL.md | tar -xf - -C "$trial/original"
python3 -B evals/audit.py --skill "$trial/original" --live "$trial/before"
python3 -B evals/audit.py --live "$trial/after"
```

Keep `score.json`, the generated repositories and the raw reports private. Compare the rate of finding broken behavior with the rate of accepting working behavior. Ambiguous labels or missing rows earn no credit. A correct label does not prove the reasoning; inspect the evidence. Once results are published, these are regression cases, not fresh holdouts.

## Routing, separate from building

```sh
trial=$(mktemp -d)
python3 -B evals/routing.py --suite dev --live "$trial/dev.json"
python3 -B evals/routing.py --suite reserved --live "$trial/reserved.json"
```

Each prompt runs in a fresh project with a synthetic skill body so invoking it never starts a build. This routing-only probe must allow skill discovery: unlike a review it uses project-only settings, the saved Claude login and just the `Skill` tool. It does not create a separate login. Do not run it with colliding installed skills or managed customizations that would affect the result. The scorer requires registration and checks actual tool calls, not mentions. For `offer` cases it also looks for the skill name **without invoking it**. Read the reply to confirm it was an offer, not a passing mention. The restricted tool menu differs from an ordinary interactive session. To compare a different description pass `--skill` pointing at its folder and use fresh output files.
