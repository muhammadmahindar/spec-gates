# Changelog

## Unreleased

### Workflow

- The installed skill now uses fresh, non-fork agents in the current Claude Code session regardless of provider. Subscription, gateway and direct API sessions use their existing routing and billing. No separate login, launcher, API key or post-install command. The local engine still prepares each disposable Git copy, checks its receipt and enforces owner decisions and timeouts. Use the same revision throughout a change.
- Opt-in headless benchmark runs check for a saved Claude subscription before each prompt. They are separate from native skill usage.

- New local, test-first changes use a resumable engine. It renders the spec, plan, tasks and test plan, records failing and passing checks in disposable copies, rechecks fixes and assembles the final proof. `verify` only exits successfully for an intact `VERIFIED` result.
- Use small changes with supervision. Medium and large workflows are experimental. They split the same review areas across more readers and require named release checks at build and audit. Existing manual changes continue with the [legacy workflow](references/legacy.md).
- Check case-to-task proof assignments before planning review. Both the audit and final record now list every task that owns a requirement.
- Planning saves checkpoints automatically on medium and large changes. `--batch N` remains a hard per-call limit on new launches, including retries. A checkpoint grants neither permission to edit nor a passing result.

### Review integrity

- Bind approvals to the exact policy and reviewed inputs, including ignored files. Refuse changed confirmation artifacts, unchanged fixes and cycles through previously rejected inputs. Keep stopped designs pinned.
- Require a positive readiness reply, retain adverse evidence across a malformed review retry and have a separate reviewer check new mutation claims.
- Lock the review ledger during each append. Propagate write failures, keep interruption records and prevent late signals from replacing a hashed report. Reviewers still run concurrently.

### Evaluation

- Add [synthetic cross-project evaluations](evals/README.md) and offline CI checks. Native failure reports distinguish behavioral assertion failures from setup, load and runtime errors.
- Add an opt-in [quality profile](evals/README.md#quality-trials) with two clean rounds at ordinary gates, finite wall, activity and launch limits, cancellation of active project checks and independent closing verification. The standard benchmark keeps its original time and launch defaults.
- Publish separate [small live results](evals/engine-results.md), [larger live results](evals/scale-results.md), [planning follow-up](evals/planning-results.md) and [offline quality controls](evals/quality-results.md).

## 0.1.0 - 2026-12-20

First version.

- Spec Kit pipeline:
  - rules
  - spec with prioritized user stories, acceptance scenarios and a clarify step
  - plan with research, data model, contracts and quickstart
  - tasks and test plan
  - red and green per task
  - drift check before the done audit
  - done audit and a four-part done-record review
- Elephant-Goldfish review of every step and every fix:
  - comprehension paraphrase
  - cross-artifact consistency
  - checks for false trade-offs and for bloat added by fixes
  - rules for settled, fixed and churn findings
  - dispute rules
- Engineering standards:
  - test-driven development
  - risk-based test plan
  - mutation testing on changed lines
  - forbidden fixes
  - design and simplicity
  - lifecycle checklist
  - small tasks
  - no comments in code
  - baselines and flaky tests
- `scripts/goldfish.sh`: isolated headless reviewers with a clean environment for setup and review, a two-commit git copy, diffs and a snapshot chain written from recorded snapshots, settings read from `goldfish.conf` in the reviewed snapshot, one timeout for setup and review that stops the whole process group (also when the script itself is killed), sealed copies of the brief and inputs, an `END OF REVIEW` completeness check, refusal to overwrite a report or to write one outside the change's `reviews/` folder, refusal to review before a passing ready run with the same reviewer command and settings, refusal of a brief that names an input the run does not provide or leaves one out, the setup's exit status and run time in setup.log, and a chained run ledger, written under a lock, with hashes of the report, brief, inputs, config, environment, command and settings.
- `scripts/brief.py`: writes every brief from the reference files: lens text, the standards sections the lenses name, artifact templates, RULES.md's commands and the inputs, word for word; leaves out what a comprehension lens must not see; refuses unknown lenses, a fix re-check without its original lenses and findings, and overwriting a brief.
- `scripts/snap.sh`: snapshots without commits, kept from `git gc` under `refs/spec-gates/`, with these commands: take, overlay, put, diff, names, files, restore, merge, export and release. Paths are literal and can come from stdin; renames show as both paths.
- `tests/run.sh`: tests for the scripts, run by a GitHub Actions workflow on Linux and macOS.

Changes from the end-to-end trial and its reviews, before release:

- brief.py replaced hand-written briefs, which twice lost a lens's standards sections and a group sentence; it refuses mixed comprehension lenses, repeated or empty lens names, a verifier with other lenses, paths outside the repository, and diff ids that are not snapshots.
- goldfish.sh requires the brief to name every input, diff and chain it is given, matches names exactly (a longer name does not count for a shorter one), lets pasted findings cite earlier runs' files, and records the setup's exit status and time on its own line.
- The comprehension lenses are named spec-comprehension and plan-comprehension.
- A fix re-check gets only its own lens set's gate-report entries, so a comprehension re-check never sees findings about the code.
- Every comprehension report in a round, a re-check's included, gets a paraphrase check under DECIDE=auto, in the same round.
- A build gate closes only when every surviving mutant is killed or claimed, and each claim was judged valid in a clean round; the done record checks this.
- Once a round is clean, its minors stay listed instead of being fixed inside the gate.
- The requirement audit gets its own close rule, and its blockers and majors go to the user with the verdict (round 9 gives the drift gate one too).
- The baseline saves the mutation sample to a file, RULES.md points at baseline files instead of copying numbers, the rules gate sees the baseline snapshot, and the rules gate checks that TIMEOUT is never below 3600 seconds.
- A finding that only another gate can fix goes to the user to defer; a minor raised by three or more reviewers is pointed out to the user.
- The drift, requirement-audit and done-record gates record approved snapshots.
- Each round's line records what changed then; where a later round's line differs, the later one holds.
- Round 8 of review: a fix re-check's pasted gate-report entries sit between BEGIN and END PASTED GATE REPORT lines, the only text where goldfish.sh lets earlier runs' file names stand; brief.py fills every slot before pasting findings, takes free text with `--review-text` and `--also-text`, and keeps symlink names; goldfish.sh refuses a main-diff brief without `--base`, ENV names it already passes, and input names that differ only in case, and works without `shasum` and with CDPATH set; snap.sh merge applies executable-bit changes, and `names`/`files` refuse paths a line list cannot carry.
- Gate stems carry the gate's name (`5-drift-r1`, `5-audit-r1`), one reviewed snapshot serves a whole round, each drift review after a fix is its own gate, audit blockers and majors go to the user before done.md is finished, a build gate needs every done-when clause, and the mutation sample is taken on the baseline snapshot.
- Round 9 of review: drift and audit gates have one round each and their own close rules, with re-runs numbered `-g<k>`; a build gate's mutant clause covers the task's changed lines, and a minor that breaks a done-when clause is fixed even after a clean round; under DECIDE=auto every blocker and major is acted on and minors are listed; retaken baselines get new file names and a user decision; template guidance lines start with `> `. goldfish.sh drops PATH folders that reach the main tree through a symlink, catches input names that collide on the file system, accepts tabs in ENV and hashes goldfish.conf as stored; brief.py checks paths in `--snapshot`, accepts symlinked absolute paths, reads a fenced Commands section whole, and gains `--chain` and `--fix-diff`; snap.sh merges the executable bit three ways.
- Round 10 of review: drift gates are exempt from CLEAN_ROUNDS alongside the audit, a drift or audit fix restarts step 5 from the drift gate, and one counter (drift gates) sets step 5's budget; every rules gate gets the baseline-snapshot diff and must report its absence, and a copied baseline also gets the diff from the snapshot it was copied from; the template rule names what is replaced and what stays, and every guidance line starts with `> `; briefs carry that rule with each template; an extra build gate closes like a task's build gate; outside DECIDE=auto a clean round needs the user's paraphrase judgment; routing a minor to the only gate that can fix it is not deferring it; under auto, steps that say "in every mode" still ask; drift and audit fixes may go back to earlier steps while those gates are open; comprehension findings are never merged with other lens sets', a partly resolved finding is carried into the next gate report, and done-record re-checks get the earlier done.md and status.md. brief.py runs from the repository root only, refuses paths the reviewer's copy leaves out (status.md, done.md, reviews/, ignored files), reads Commands from RULES.md in `--snapshot`, keeps the names of symlinked folders (reversed in round 11), refuses multi-line text, writes UTF-8 atomically, and requires `--fix-diff` for a fix re-check and `--chain` for done-tasks. goldfish.sh refuses input names with whitespace and comment lines in goldfish.conf, reads a name up to whitespace or closing punctuation, skips glob patterns, and keeps relative PATH entries.
- Round 11 of review: a baseline retake runs on the baseline snapshot with only the changed rule and tool files laid over it, in an exported copy, so the change's own failures never become baseline; RULES.md's Baseline records where a copy or retake came from, is a record rather than a rule (no version bump), and the rules gate checks the diffs that tie it to the code only when it changes; baseline failures the user does not accept are fixed in a separate change first; the user's approval for RULES.md and goldfish.conf edits starts once their rules gate has closed; decisions are recorded with who made them; the done-findings lens checks the full clean-round rule and every done-when clause; under DECIDE=auto a minor raised by three or more reviewers is fixed in the next fix round. brief.py needs `--snapshot` for every lens brief and checks paths and reads RULES.md only there (a path through a symlinked folder is refused, since the snapshot stores the link), applies goldfish.sh's input-name rules, and reads `~~~` fences. goldfish.sh counts a provided name followed by `:line` or `|`, accepts provided names holding glob characters, treats an unprovided reference holding one as a pattern, and records report paths from the repository root; snap.sh diff keeps NUL bytes; both scripts print their whole header as usage.
- Round 12 of review: a baseline failure the user does not accept stops the change until a separate change fixes it, after which step 0 runs again on a new start snapshot; every baseline take runs in an exported copy prepared with the scratch setup, is numbered (`0-baseline-<k>-*.txt` from 1) and is taken again whenever a file outside the specs folder changes after it; a copied baseline's rules gate gets both diffs; changing a rule an earlier change approved needs the user in every mode; the paraphrase check reads spec.md from the reviewed snapshot; a verifier gets the files it cites as `--review`; the done-runs lens exempts ready runs from the goldfish.conf check, the done-table lens follows the verdict rule exactly, and done-findings checks extra build gates' no-new-failures clause; the copied template rule runs to the end of its paragraph; chain lines in the template are not indented. Round 11 also showed the paraphrase to the user after each round and checked carried entries against the re-check report that carried them. goldfish.sh and brief.py accept input names of letters, digits and `_+.-` only, so a name after `.goldfish-inputs/` ends at the first other character (`name:42`, `name#L42`, `name...`); goldfish.sh refuses `VIRTUAL_ENV` in ENV and handles paths starting with `-`; brief.py checks paths with `git ls-tree` (submodules included), names the symlink when a path goes through one, and leaves case alone in the left-out check.
- First CI runs: goldfish.sh feeds `grep -q` from here-strings, so an early exit under pipefail cannot fail a match; brief.py reads `--review-text` and `--also-text` as UTF-8 from their raw bytes whatever the locale, and refuses them when they are not UTF-8.
