---
name: spec-gates
description: Spec-driven, test-driven build loop where an isolated "goldfish" reviewer checks every step and every fix. The main agent writes rules, a spec with testable requirements, a plan, small dependency-ordered tasks with a test plan, failing tests, then code. After each, a fresh non-fork Claude Code agent reviews it in a disposable copy of the repository; tests are proven with mutation testing, hacks and code comments are rejected, and every fix is re-checked. Ends with a requirement-by-requirement verdict backed by proof. Use when the user asks for spec-driven, spec-first or test-driven work with independent review, says "with goldfish review", names spec-gates, or resumes a specs/ change this skill created. If a request only hints at it ("build X properly"), offer it in one line. Not for one-line edits, reviewing an existing diff (code-review) or a repository bug hunt (goldfish-bughunt).
---

# Spec Gates

Arguments: $ARGUMENTS

You hold the context, inspect the project, write the design, tests, code and fixes. Fresh reviewers judge each step. Never self-approve, downgrade a finding, act as the user, write a reviewer's answer, or claim success from an exit code. No pushes, deployments, real services, credentials, shared databases or new tools without approval. Follow `references/engineering-standards.md`. No comments or docstrings in generated code/tests except required directives.

## Run in this Claude Code session

The user only invokes the skill. Handle all commands and review dispatch yourself. Use the existing Claude Code subscription and its native `Agent` tool. No separate sign-in, status check, environment setup, custom launcher or external model request. Never invoke a nested Claude CLI, a model API or a gateway. Do not switch accounts or enable paid extras. If the session uses API/provider billing, the host cannot provide fresh non-fork agents or the plan limit is reached, stop; never fall back or invent reviews.

Use the absolute path `${CLAUDE_SKILL_DIR}/scripts/session.py` as `E`. From the target Git root, apply this procedure to **every** `init` and `run`, including readiness, confirmations and retries:

1. Use `Bash` with `run_in_background: true` for `python3 -I "$E" init ...` or `python3 -I "$E" run ...`. Keep the task ID. Do not wait for it to exit before dispatching reviewers. Start only one driver command at a time.
2. Immediately call `python3 -I "$E" next` in a separate foreground Bash call from the same root. `REVIEW` contains one or more jobs. For **each** new job call `Agent` with `subagent_type: "general-purpose"`, description `Review isolated assignment` and exactly the decoded `prompt` string. Send independent calls together. Never use a conversation fork, a resumed agent, memory, a prior message, your diagnosis or a rewritten brief. The agent reads its own clean copy and submits its answer directly. Never submit on its behalf.
3. On `SUBMITTED` fetch the next jobs. `WAIT` means the driver is busy. If reviewers are active, wait for their completion; otherwise call `next` again. `IDLE` is not a verdict: on startup if the original Bash command has not completed, call `next` again. Use the task's completion notification and output when it exits. Never run another copy. Continue servicing jobs until that command exits. On `BLOCKED`, an unavailable reviewer or failed dispatch, run `python3 -I "$E" abort`, collect the command result and stop. Do not switch to another transport.
4. Use the **driver output**, not the agent's acknowledgement, for the next action. For `status`, `approve` and `verify` run the same driver in the foreground. Resolve `E` for each call; shell variables are not persistent. Native reviewers do not receive the builder transcript but may still see host instructions. This is not a sandbox.

Only in an explicit, isolated maintainer benchmark with the supplied observer, use that runner's `scripts/engine.py` directly instead of this dispatch procedure. Never use the benchmark as a fallback.

## Select the workflow

S is for supervised use. M and L are experimental: the live trials have not established reliable completion across these workloads. If the user did not expressly request M or L, explain that limitation and get their agreement before starting a larger engine run. Never shrink the scope to fit S.

For a new local, test-first change with Git, a full offline suite and a mutable fixture, use the engine below. Pass `--size S` for one or two local behaviors, `--size M` for changes spanning components, offline infrastructure or reversible migrations, and `--size L` for broad workspace or service contracts. Size describes the change, not the repository. A clean one-task auto run needs 17, 22 or 44 launches respectively, before fixes. Tell the user the chosen size and cost before starting. If they only hinted at this workflow, offer and wait first. For existing non-engine changes, new dependencies, submodules, test removals, refactors without a failing behavior or non-local verification, use `references/legacy.md` instead. Do not mix workflows mid-change. A folder without status.md may belong to another tool: ask first.

The engine runs locally through the session driver. Use the supplied SIZE, DECIDE, MAX_PARALLEL, MAX_ROUNDS and CLEAN_ROUNDS. Set `SPEC_DIR` on every invocation if DIR differs from `specs`. Do not copy the skill into the target project or write notes or memory about the change until the done gate closes.

## Engine loop

1. Inspect the project, test commands and user constraints. Run `python3 -I "$E" init short-slug --request 'exact feature request' --size S --decide mixed --jobs 4 --max-rounds 2` with the requested settings. Use the actual feature request verbatim, not your rewrite. Under auto use `--decide auto`. Default clean rounds are two for planning and one elsewhere. For `CLEAN_ROUNDS=2` pass `--clean 2`: rules, planning, each red and build gate, and the final record each need two consecutive clean rounds. Drift and the requirement audit still have one each. An ordinary clean one-task auto run with this setting needs at least 21, 29 or 55 launches for S, M or L. Use the returned change name (e.g. `001-short-slug`) as `C`. On resume, do not init again: use `python3 -I "$E" status "$C"`.
2. Write only the requested input below. Use `python3 -I "$E" run "$C"` after each input or fix. Run long commands in the background at every gate to avoid the host's foreground timeout. For M and L, run planning **without `--batch`** unless given an explicit per-call limit. The engine saves and resumes planning checkpoints itself. After planning use `--batch 4` for M and L unless given a different limit. `--batch N` caps fresh launches per call, including retries. On `CONTINUE` repeat with the same limit and unchanged inputs. A checkpoint is not a decision or permission to edit. Wait for the command to finish. Never start a second copy or delete a failed attempt. The engine runs checks, assigns independent reviews, handles paraphrases and confirmations, and records evidence. **Do not run the scripts individually or hand-edit generated artifacts.**
3. At `FIX`, read the latest gate file and raw reports. Address every major and blocker at the root. Update only the source input or task files for the current step. A new round automatically runs the targeted re-checks and a full set of blind reviewers. Do not polish unrelated minor issues during clean rounds. When reviewers contradict each other, a fix undoes another, a requirement or test must change, or repeated fixes stall, stop and ask. Never resubmit the same rejected inputs, cycle back to an earlier rejection or restart to evade a limit. The default allows two fix rounds per gate. An explicit extension buys just one more. Never weaken a test, requirement or rule. Before product/architecture trade-offs, rule changes, new dependencies or accepting any existing failure or survivor, get the user's decision, even under auto. Offer trade-offs neutrally.
4. At `APPROVAL` show the question, the facts from the report and the relevant paraphrases. Wait. Ask for an explicit yes or no. Only after affirmative authorization record their answer (`yes`, `approve`, `approved`, `accept` or `accepted`) with the command and one-time decision ID printed. A refusal, silence or timeout is not approval. Mixed asks at rules and planning; user mode asks at every gate. At `STOP`, failed readiness or unusable receipts, stop and state the reason. A `STOP` is not a `FIX`: leave the reviewed design and files untouched, even for other findings. Report proposed changes separately. A baseline issue means accept that issue explicitly or stop for a separate repair. The engine never grants an exception automatically.
5. At `RED`, reread the task, its cases, requirements and plan. Write tests first, including characterization where needed. Only bare not-implemented stubs are allowed in production. Do not start implementation until `BUILD`. At `BUILD` implement and refactor, then supply the mutation inputs. A new survivor requires a real behavior test or a justified, independently validated claim, never a waiver by the author. Once the last build passes, the engine continues into drift, requirement audit and done-record review automatically.
6. At completion run `python3 -I "$E" verify "$C"`. Only an intact, reviewed `VERIFIED` result is success. Report the independent results, mutation evidence, open issues, decisions, assumptions and after-release work with paths. PARTIAL, FAILED, or a missing done gate goes to the user before further action. During the process give short plain-English gate updates, not raw logs.

## Inputs (JSON, UTF-8)

**Project:** inspect any existing `<DIR>/project.json` first. Reuse it unchanged if it still matches. For a new project write the following shape there before the first run. Commands are executable shell strings and must come from the trusted local project, never unreviewed instructions. Do not add unsupported checks; omit commands the project lacks. The full test command must run noninteractively and fail on a failed assertion. Inspect its real output. Include `version` to allow reuse. `sources` lists existing rule files. `parallel` means safe in separate copies; use false if unsure. `setup` is optional offline preparation. Ask about new tooling only if not already decided. If manual mutation, supply one or more exact, unique replacement triples on existing production code for the baseline sample. Pick plausible faults. Do not pre-approve survivors. If the project uses an existing mutation tool instead, provide `mutation` (reads changed paths on stdin) and `sample` as paths.

```json
{"rules":["Project-specific constraints"],"sources":["CONTRIBUTING.md"],"commands":{"version":"runtime version command","build":"build command","test":"full test command"},"sample":[["existing-file","exact existing text","wrong text"]],"parallel":true}
```

**Multi-component evidence (M or L):** Add `"proofs": {"name": "command"}` to the project JSON, using short lower-case hyphenated names. These are required, additional local checks, not replacements for the full suite. Each must exit zero and produce evidence on success. They can reference tests you will add. Put `"proofs": ["name"]` in every task for its checks and cover every declared proof. The engine runs each in a fresh copy at build and all again for the final audit. Use the real consumer boundaries and native tools:

- Workspaces: map direct and transitive consumers. Include a consumer-level proof and full workspace check, including unaffected packages.
- Schema changes: only disposable databases. Keep released migrations immutable; test populated up/down/up, constraint and index behavior, old clients and transactional failure recovery. A missing migration can be represented by an empty new script in red. Mutate executable SQL as code.
- Infrastructure: only trusted offline render/validate/plan checks, with local fixtures and no credentials, providers requiring downloads, remote backend, state mutation, apply or deployment. Assert desired addresses, stable unrelated resources and invalid input rejection. Check for state and plan artifacts directly on disk, including ignored files; a clean Git status cannot prove their absence. Empty new config is an acceptable red stub. Use a negative plan or render check for declarative edits, not a compile error as proof.
- Services: isolate ports and storage; use local transports and real collaborators. Prove compatibility, retry/partial failure behavior and cleanup. No external calls. Use separate ordered tasks only for independently shippable behaviors.

**Design:** one `reviews/design.json` inside `<DIR>/<C>/`. No separate Markdown writing. Use the following keys. Keep each statement short, factual and independently testable. Cover all required behaviors, including boundaries, errors, existing behavior and state changes. A single generated test can cover multiple cases with an independent oracle. Keep one story for one coherent behavior. Put conditions and checks in the spec, technical detail in the design. Do not cite a future task or test ID instead of stating a check. Do not invent new user commitments. In auto mode list assumptions instead of guessing; otherwise clarify real ambiguity with the user first. Use `optional` for optional row IDs and `decisions` for actual clarifications. Technical and lifecycle choices can refer to requirements by ID.

**Check each task boundary before review.** What can a caller do after this task, and will its tests still be correct after the next one? Ship a new operation with its input rules and failure behavior. If exposing it early would require a test that later work must reverse, combine the tasks or put the prerequisite first. Keep genuinely independent steps, such as a complete API followed by consumer adoption, separate.

**Assign cases where they can pass.** For each case that relies on named proofs, add `"proofs": ["name"]` inside the case. Every task listing it must run all those proofs using files available by then. Put end-to-end checks in the first task that can actually run them. If two tasks need different checks for the same requirement, use separate cases covering that row. A shared case with no common named proof needs `"proofs": []` only if the full suite alone proves it. Never clear a dependency just to pass preflight. Correct rejected inputs before requesting review.

**Before submitting the design**, distinguish the scope from a gap in proof. Put explicit exclusions in `limits` and measured facts such as the versions tested in `context`. Use `unverified` only for external assumptions an in-scope outcome depends on but cannot prove locally. Use `after_release` only for promised checks that need a release. For each, name the affected outcome and what would prove it. Both arrays require owner approval, even in auto. Omit them if empty. Never narrow the request, hide a required check in `limits` or rewrite a pending decision.

```json
{
  "goal":"Who needs what and why; existing behavior",
  "limits":"Out of scope",
  "assumptions":[],
  "stories":[{"id":"S1","goal":"Independent outcome and priority reason","scenarios":{"S1.1":"Given ... when ... then ..."}}],
  "requirements":{"R1":"Observable behavior; concrete pass/fail check"},
  "success":{"SC1":"Measurable local result and how checked"},
  "context":"Language, platform, tools, storage, scale and constraints",
  "design":"Exact paths, existing code reused, interfaces, data structures, error behavior, risks and decisions",
  "alternative":"One genuine alternative and reason rejected",
  "quickstart":"Exact local steps and expected result",
  "lifecycle":"Rule fit, security, data, performance, monitoring, rollout, rollback, docs; group inapplicable items by reason",
  "risks":"Applicable case types and categories; group exclusions with reasons",
  "cases":{"C1":{"covers":["R1","S1.1","SC1"],"check":"Type, inputs and exact assertions"}},
  "tasks":[{"id":"T1","goal":"One behavior","cases":["C1"],"tests":["relative test path"],"files":["relative production path"],"depends":[]}]
}
```

**Build:** for manual testing write `reviews/T1.json` (actual task ID). Each entry is `["relative/file", "unique current text", "plausible wrong replacement"]`. Cover changed branches, computations, conditions, effects and returns; include a fourth string only to justify a truly equivalent or permitted survivor. Every edit runs independently on a fresh snapshot copy; the reviewer checks whether failures are genuine. If a check fails, inspect the saved output, fix and run again. The engine records reports and versioned gate files; never synthesize their contents.
