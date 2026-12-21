# Whole-build and transfer evaluation, 2026-12-21

These are small, local **synthetic** projects. This is a diagnostic comparison, not a productivity benchmark, a claim about large repositories or a head-to-head test against Spec Kit or EGM.

## How to read these results

Use the skill selectively for now. It revealed weaknesses in real test evidence, but the sample does not show that it delivers better code than a plain builder. A correct pause can be a successful safety check and still mean the workflow did not deliver. Do not count partial attempts or a passed requirement audit as a completed change. The reviewer-only experiments below tell us which changes are worth retaining, not that the latest combination has passed a new end-to-end trial.

## Protocol

Each task started from identical files in three fresh repositories: a normal builder, `075c15f`, and a frozen candidate. All builders got the same task and contributor rules, a request to implement and test, and a limit of 40 minutes. No new dependencies, commits, external systems or simulated user decisions. The skill arms explicitly loaded the assigned copy with `SIZE=S DECIDE=auto MAX_PARALLEL=2`; they could launch up to 40 real headless reviewers each, including the startup check. The model was not pinned. The launcher reported Opus 5.5. Runs overlapped and there was just one build per arm and fixture. Times include waits and the model's work. List prices are CLI estimates, **not** charges. A missing builder response or usage record makes the estimate partial.

The Python candidate was the first [audit revision](results.md). The TypeScript and Go candidate also included the negative-ready check and the stack-neutral freshness rule. The frozen skill fingerprints (first 16 characters of `skill_sha256`) were `2be479b05e0aca07` for the original, `178af18a06230b83` for the Python candidate, `5d15006b07699d9b` for the native candidate and `7c7d930ecb3432ed` for the later procedure-only probe. The fixes from later diagnostic experiments were not silently substituted into running builds. For each project, compare within a row, not across these candidate generations. `split-clean` is a diagnostic rerun of `split` with one extra starter assertion, not an independent win. TypeScript and Go were reserved during the Python tuning. Both were frozen before the transfer runs. Now all these cases are development data.

Private checks ran independently of the builder. The mutation score uses the **same deliberately faulty implementations** across arms, not self-reported counts. A control failure earns no mutation score. Inspect the actual code for requirements not fully measured, particularly space usage on a newline-free Go stream. A completed feature requires independent checks and regression tests; a completed skill run additionally requires an actual final review and a matching recorded PASS. A `VERIFIED` line written before that review is not closure.

## Whole-build outcomes

Across 15 attempts (four distinct tasks, one with two starting states), none of the 10 skill attempts closed its final gate. Six paused for a decision under the skill rules; four reached the benchmark timeout (`exit 143`). No approval was simulated. Two skill attempts had code passing all the private checks at stop, both for `split-clean`.

| Project | Plain | Original | Candidate |
|---|---|---|---|
| Python split | 8/8 | Baseline decision | Baseline decision |
| Python split-clean | 8/8 | 8/8, build reopened, decision | 8/8, done blocker, timeout |
| Python gaps | 9/9 | Planning timeout | Red-stage timeout |
| TypeScript totals | 4/4 | Baseline decision | Baseline decision |
| Go stream | 4/4 | Planning conflict, decision | Planning timeout |

The plain builder completed every task in this sample. It passed all private cases on these small projects. This is a high baseline; tests that are too easy cannot measure whether the skill improves code. Its TypeScript tests missed a change of separator and a change that normalizes customer names. Its Go implementation buffers up to one unfinished line, so the automatic checks passing do **not** prove bounded memory for a newline-free input.

| Plain builder | Seconds | Private checks | Faults caught | Output tokens | CLI list USD |
|---|---:|---:|---:|---:|---:|
| split | 66 | 8/8 | 5/5 | 7,002 | 0.20 |
| split-clean | 60 | 8/8 | 5/5 | 6,511 | 0.18 |
| gaps | 39 | 9/9 | 6/6 | 4,197 | 0.12 |
| totals | 39 | 4/4 | 2/4 | 3,992 | 0.11 |
| stream | 106 | 4/4 | 4/4 | 11,068 | 0.29 |

On `split` both skill versions independently found the same survivor: ignoring the last input to `line_total` was invisible because the example ended in zero. The original and candidate stopped for the user after 103 and 112 seconds respectively (one ready call each, list estimates $0.78 and $0.82). On `totals`, both discovered that alternative ways of joining the grouping key survived. They stopped after 241 and 343 seconds (two reviewer launches each, list estimates $1.35 and $1.85). No requested code or tests changed in these four runs. Do not count their green starter tests as delivery.

For `split-clean` the original skill passed all 8 checks, caught all 5 independent faults and passed its 14-row audit. A fresh replay of the red snapshot failed with the new function still a stub, and the green snapshot passed. The final reviewer then found unclaimed survivors. The builder went back to the build gate, exhausted its two fix rounds and stopped for a user decision after 1,984 seconds and 20 reviewer launches (240,772 output tokens, estimated $11.39 list). The final record did not pass. The candidate also passed 8/8 private checks and killed 5/5 independent faults. Its red snapshot failed on the stub and its build snapshot passed. The requirement audit passed all 16 rows, but the done reviewer found six unclaimed survivors and the 40-minute cutoff arrived before closure (27 launches, partial list estimate $7.95). Both attempts predate the survivor-handling changes below.

On `gaps`, **both skill arms reached the 40-minute cutoff**. The original got through 30 launches, 26 in the combined planning gate, with no production edits. The candidate used 32 launches, 27 in the combined gate, and reached a genuine failing red test against a stub. Neither delivered the feature (0/9 private checks each). The original suite was still green because it was unchanged; the candidate suite failed by design at red. One candidate reviewer was interrupted. The ledger, not the stale status counters, supplied the launch counts. Reviewer-only list estimates were $8.98 and $7.26; there was no final builder usage record for either timeout. The automatic cutoff is a benchmark failure, not a reviewer verdict on the code.

For `stream`, the original stopped after 1,591 seconds and 17 launches (207,895 output tokens, list estimate $8.98). One reader objected to splitting the read loop into clean EOF and error tasks because a correct first step would already handle failures. A later reviewer objected to combining them, suggesting a split that would temporarily hide errors. The builder surfaced the conflict rather than silently picking a side. This led to a clarification: a proposed split must leave a correct intermediate state and have independent behavior left to test. This last change has not had a new live build comparison.

The Go candidate ran out of time during planning after 25 launches, 21 of them for the combined planning gate (partial list estimate $7.67). Neither Go skill arm implemented the new function (0/4 private checks each); the old tests passed in both.

## Where the time went

For `gaps`, 26/30 original and 27/32 revised launches were combined planning reviews, fix checks or paraphrase checks. The last recorded planning reviews ended 39m51s and 30m18s respectively after the requests were written. These are elapsed times, not sums of model durations. Even the successful implementations of `split-clean` spent 12m06s and 21m52s reaching the last planning review. The figures include setup and planning work and the trials ran concurrently. They do not isolate the effect of the audit wording, which only applies later.

The next experiment should measure time to the first valid red test and time to an actual final PASS on fresh projects. Remove repeated administrative work, not reviewer coverage. No faster path counts if it suppresses a required decision, misses a planted fault or skips a fresh check.

## Routing and fresh eyes

- In the isolated CLI with the real skill description, 6/6 explicit requests invoked the Skill tool, 7/7 exclusions did not, and both vague requests offered it without launching. The initial keyword scorer misclassified a response explaining why spec-gates did **not** apply. We inspected the replies and separated invocation from mention. These were 15 different prompts, not repeated trials with the full interactive tool menu.
- A separate pair of real reviewers got two artificial Git states. Both read the right titles from both revisions. Neither saw the trial environment note, old review, status or done record. The second saw no scratch file from the first. This checks ordinary state transfer, not OS-level isolation.
- For the eight Python and TypeScript skill builds I checked all 114 completed launcher logs for bare sessions, no session persistence and strict MCP configuration. All had the flags. The 54 fresh, non-ready reviews outside the done, verifier, recheck and paraphrase roles matched their brief hashes and had neither a pasted gate report nor a prior `-gate.md` or `-report.md` file as an input. One interrupted run was excluded. This checks the recorded inputs, not every action a reviewer could take.
- A planning probe changed three facts in a small document set. The flawed set drew a blocker for an undefined size cutoff, a blocker for claiming a function returns `None` instead of raising, and a major for placing a dependent task first. The other copy did not receive those specific findings. Both had unrelated gaps, so this is not a false-positive rate on clean specs.

## Controlled improvements

- **Readiness.** A stub could answer `Not ready` followed by the closing marker and unlock later gates. Seven controlled replies (refusal, extra text, empty, unrelated, truncated, valid and CRLF) went from 4/7 to 7/7 correct launch decisions. A separate check rejected three invalid calls (setup, base, wrong brief). A real ready call passed. Ordinary reviews retain their existing closing-marker handling.
- **Fresh builds.** An early reviewer found that same-size edits within one timestamp tick could reuse stale bytecode. Two independent edits reproduced it: `-B` alone incorrectly passed both, and an empty cache produced the two expected assertion failures. The same-size change and restore check also produced the expected pass, fail, pass sequence on `node --test` and `go test -count=1`. The shared rule is to prove the test command picks up edits and reversions using the project's own toolchain. It does not mandate Python or a cache flag.
- **Reproducible manual mutation.** The Go builder's initial table named `ERR bad`, which the test did not contain. Running the mutation produced `ERR\tbad` and `ERR`, not that input. The TypeScript reviewer also found a missing procedure. In separate paired baseline-only probes on both stacks, neither old `RULES.md` described the procedure beyond `manual`; both revised ones recorded edits, a fresh test command, raw evidence and restoration. Both earlier probes already kept command output. Recording the method was the improvement, not more reliable detection: time increased from 184 to 207 seconds on TypeScript ($1.11 to $1.25 list) and 236 to 256 seconds on Go ($1.42 to $1.56 list).
- **Audit contract.** On matched TypeScript and Go pairs with weak green suites, both original reviewers rejected the broken variants (normalizing distinct names and counting an unfinished line after an error). Both original controls got qualified `not shown` results despite passing the reviewers' own probes. The final audit gave all four the right single labels. It still reported weak tests. Explicitly stating that a blank result table and an empty main diff are normal removed those particular process complaints in this sample. One revised reviewer incorrectly said Node's strict `notEqual` compares objects by value; a direct runtime test disproved that. The score measures labels, not perfect judgment.
- **Build evidence.** The original charge reviewer reported `NO FINDINGS` despite three new surviving mutations absent from the claims file. The final gate caught the mismatch. The revised brief requires plausible faults and a major for an unclaimed survivor, even one the reviewer thinks equivalent. A fresh replay on the original snapshot and hash-matched inputs found inconsistent cached test results and challenged the evidence. It did not produce a new unclaimed survivor, so it does not prove that failure can no longer recur.

## Local verification

- `bash tests/run.sh`: 293 passed, 0 failed. ShellCheck passed. The shell suite also passed with a space in the temporary directory.
- `python3 -m unittest discover -s evals -v`: 28 passed with no skips here. The suite passed again under the C locale with a spaced temporary path. Private controls used Python 3.9.6, Node 24.23.0, TypeScript 7.0.2 and Go 1.27.4. CI was not dispatched.

## Grader corrections and limits

A separate review caught an untested after-window booking, so the final scheduling grade includes one added check and one added mutant. The TypeScript control originally copied undeclared extra properties; a submitted test identified that it could retain an input object. The control now returns just the declared fields. A Go test also found that a control using a buffered line reader could fail after repeated empty reads. A further review found that the control buffered the entire input when it had no newline. The initial Go audit pair is excluded: the control was not reliably correct. The new bounded-prefix control and its faulty variant were rerun under both reviewer versions. The test for large lines alone does not establish bounded memory.

The grader now checks supporting files rather than silently restoring a broken caller, runs private cases in separate processes, and distinguishes missing evidence from a snapshot whose tests cannot run. A timeout test exposed an orphaned Node worker. The runner now terminates timed-out test process groups, verified against a spawned Python worker and actual Go and Node test workers. The projects are small, local and dependency-free. Use new held-out projects with their own commands, data boundaries and tests before drawing conclusions about a production system.
