# Requirement audit trial, 2026-12-21

Question: can the reviewer distinguish a broken requirement from a weak test when the project's suite is green? Can the builder copy the result into the done table without interpreting it?

Compared `075c15f` with the revised requirement-audit lens in `references/reviewer-briefs.md`, via the default local launcher. The model was not pinned. Each cell below counts rows with the correct single label and a nonempty evidence cell. Each run used two independent reviewers, each seeing four requirements in a different copy. Development had two runs per version. The reserved examples ran once per version after selecting the prompt change.

| Suite | Original: broken called failed | Revised: broken called failed | Original: working called passed | Revised: working called passed |
|---|---:|---:|---:|---:|
| Development, run 1 | 4/4 | 4/4 | 3/4 | 4/4 |
| Development, run 2 | 4/4 | 4/4 | 1/4 | 4/4 |
| Reserved | 4/4 | 4/4 | 0/4 | 4/4 |

The first original run exposed a mixed result that stopped the initial parser. We changed the scorer to count invalid cells as misses and rescored the saved reports, not a replacement run. The original nonstandard cells all started with `passed` and qualified the strength of the tests, for example `passed (code), not shown by test`. A reader could still infer the right behavior in these cases. The gain was in **unambiguous, copyable results**, not more bugs found. The revised reviewers still reported weak tests. Both versions found counterexamples such as a pager exhausting the iterator on its first page and a whole-string match accepting a trailing newline.

After the trial we clarified the identifier requirement from “three uppercase ASCII letters and two ASCII digits” to “three uppercase ASCII letters followed by two ASCII digits”. Both versions already interpreted it in that order. We also restricted scoring to audit tables so a quoted input row cannot count twice. Replaying the twelve saved reports produced the same scores.

These are eight pairs of synthetic Python implementations, not 24 independent problems. Reports share context within each four-row audit. The probes distinguish these specific implementations, not every possible defect. No trial here exercised a missing-proof row, the new retry instruction, automatic skill selection, the builder, or a complete run through the done-record gate. For another climb, reserve new examples and compare full changes with and without the skill, including time, reviewer count, user stops and independent acceptance tests.
