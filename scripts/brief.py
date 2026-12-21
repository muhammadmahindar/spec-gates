#!/usr/bin/env python3
"""Write a reviewer brief from references/reviewer-briefs.md, word for word.

  brief.py [--rules <DIR>/RULES.md] --lens <name>[,<name>...] [--original-lens <name>[,...]]
           [--main-diff] [--review <path>]... [--review-text <text>]... [--input <file>]...
           [--diff <A>[..<B>]]... [--fix-diff <A>[..<B>]] [--chain] --snapshot <S>
           [--also <path>]... [--also-text <text>]... [--also-input <file>]...
           [--template <artifact>]... [--findings <file>] [--original-report <file>]... <out>
  brief.py --ready <out>
  brief.py --paraphrase spec|plan --report <comprehension report> --spec <spec.md> <out>

Run it from the repository root; paths in the brief are written from there, and --rules defaults to
<SPEC_DIR>/RULES.md. Lens names are the bold names under "## Lenses" in reviewer-briefs.md; a
comprehension lens is never mixed with another lens. The brief template's slots are filled only
with that file's lens text, the engineering-standards sections the lenses name, the templates.md
artifacts given with --template, RULES.md's Commands section, and the items given here. Input files
(--input, --also-input, --original-report) are listed under their file names in .goldfish-inputs/;
give the same files to goldfish.sh, which refuses a brief that names an input it was not given, or
an input the brief does not name. A --diff is listed under the name goldfish.sh gives it (B
defaults to --snapshot); a fix re-check's --fix-diff, which it needs, is listed the same way,
followed by "(the fix alone)". --chain lists the chain.txt goldfish.sh writes for its --chain; a
brief with the done-tasks lens needs it. --snapshot is the snapshot under review: --review and
--also paths must exist in it and be in the reviewer's copy (not status.md, done.md or a reviews/
folder of a change: give those with --input), and are written as given, normalised; RULES.md and
its Commands are read from it. Input files must exist, with names that hold no whitespace, are not
reserved (setup.log, chain.txt, diff-*.txt) and differ ignoring case, as goldfish.sh requires.
--review-text and --also-text are written as given, on one line. Each artifact template is given
with templates.md's rule for reading templates. A fix re-check's --findings text is put between the
lines BEGIN PASTED GATE REPORT and END PASTED GATE REPORT, where goldfish.sh lets names of earlier
runs' files stand. Refuses to
overwrite <out>.
"""
import argparse
import os
import pathlib
import re
import subprocess
import sys

REFS = pathlib.Path(__file__).resolve().parent.parent / "references"
COMPREHENSION = {"spec-comprehension", "plan-comprehension"}
PASTED = ("BEGIN PASTED GATE REPORT", "END PASTED GATE REPORT")
FINDINGS = "\0findings\0"


def fail(message):
    sys.exit("brief.py: " + message)


def utf8_text(arg):
    try:
        return os.fsencode(arg).decode("utf-8")
    except UnicodeDecodeError:
        raise argparse.ArgumentTypeError("not UTF-8 text")


def fenced_block(text, after):
    start = text.find(after)
    if start < 0:
        fail("reviewer-briefs.md has no '%s'" % after)
    m = re.compile(r"^```markdown\n(.*?)\n```$", re.S | re.M).search(text, start)
    if not m:
        fail("no markdown block after '%s'" % after)
    return m.group(1)


def top_sections(text):
    sections, name, lines, fence = {}, None, [], None
    for line in text.splitlines():
        mark = re.match(r" {0,3}(`{3,}|~{3,})", line)
        if mark and fence is None:
            fence = mark.group(1)
        elif mark and mark.group(1)[0] == fence[0] and len(mark.group(1)) >= len(fence) and not line.strip(" `~"):
            fence = None
        if fence is None and line.startswith("## "):
            if name is not None:
                sections[name] = "\n".join(lines).strip()
            name, lines = line[3:].strip(), []
            continue
        if name is not None:
            lines.append(line)
    if name is not None:
        sections[name] = "\n".join(lines).strip()
    return sections


def lenses(briefs):
    part = briefs.split("\n## Lenses\n", 1)
    if len(part) != 2:
        fail("reviewer-briefs.md has no '## Lenses' section")
    found = {}
    for m in re.finditer(r"^- \*\*([a-z0-9-]+)\*\*: (.+)$", part[1], re.M):
        if m.group(1) in found:
            fail("two lenses are named %s in reviewer-briefs.md" % m.group(1))
        found[m.group(1)] = m.group(2)
    return found


def section_numbers(lens_text):
    m = re.match(r"Standards sections? (\d+(?:(?:, and |, | and )\d+)*)", lens_text)
    return [int(n) for n in re.findall(r"\d+", m.group(1))] if m else []


def standards_section(standards, number):
    for title, body in top_sections(standards).items():
        if title.startswith("%d. " % number):
            return "## " + title + "\n\n" + body
    fail("engineering-standards.md has no section %d" % number)


def artifact_template(templates, name):
    sections = top_sections(templates)
    if name not in sections:
        fail("templates.md has no artifact '%s'" % name)
    if not re.search(r"^```", sections[name], re.M):
        fail("templates.md artifact '%s' has no template block" % name)
    return sections[name]


def fill(text, slot, value):
    if text.count(slot) != 1:
        fail("the brief template no longer has exactly one slot '%s'" % slot.strip())
    return text.replace(slot, value)


def git(*args):
    done = subprocess.run(["git"] + list(args), capture_output=True, text=True, encoding="utf-8")
    return done.stdout.strip() if done.returncode == 0 else None


def read(path):
    return pathlib.Path(path).read_text(encoding="utf-8")


def tree_of(snapshot):
    tree = git("rev-parse", "--verify", "-q", snapshot + "^{tree}") if snapshot else None
    if not tree:
        fail("%r is not a snapshot in this repository" % snapshot)
    return tree


def from_root(root, item, snapshot):
    if os.path.isabs(item):
        head, tail = os.path.normpath(item), []
        while os.path.realpath(head) != root:
            if os.path.dirname(head) == head:
                fail("%s is outside the repository" % item)
            head, part = os.path.split(head)
            tail.insert(0, part)
        rel = os.path.join(*tail) if tail else "."
    else:
        rel = os.path.normpath(item)
    if rel == ".":
        fail("%s is the repository root, not a path inside it" % item)
    if rel == ".." or rel.startswith(".." + os.sep):
        fail("%s is outside the repository" % item)
    spec_dir = os.path.normpath(os.environ.get("SPEC_DIR", "specs")) + os.sep
    under = rel[len(spec_dir):].split(os.sep) if rel.startswith(spec_dir) else []
    if len(under) >= 2 and under[1] in ("reviews", "status.md", "done.md"):
        fail("%s is left out of the reviewer's copy; give it with --input or --also-input" % rel)
    if not git("ls-tree", snapshot, "--", rel):
        parent = os.path.dirname(rel)
        while parent and not git("ls-tree", snapshot, "--", parent):
            parent = os.path.dirname(parent)
        if parent and "120000" in git("ls-tree", snapshot, "--", parent).split()[0]:
            fail("%s goes through %s, a symlink in snapshot %s; name the folder it points to" % (rel, parent, snapshot))
        fail("no file or folder at %s in snapshot %s" % (rel, snapshot))
    return rel + "/" if item.endswith("/") else rel


def check_inputs(files):
    seen = set()
    for f in files:
        name = os.path.basename(f)
        if not os.path.isfile(f):
            fail("no input file %s" % f)
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_+.-]*", name):
            fail("input file names use only letters, digits and _ + . - and start with a letter or digit: rename %r" % name)
        low = name.lower()
        if low in ("setup.log", "chain.txt") or (low.startswith("diff-") and low.endswith(".txt")):
            fail("input names setup.log, chain.txt and diff-*.txt are reserved: %s" % name)
        if low in seen:
            fail("two input files are named %s, ignoring case; rename one" % name)
        seen.add(low)


def joined(names):
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def items(lines):
    return "".join("- " + line + "\n" for line in lines)


def write(out, text):
    path = pathlib.Path(out)
    if os.path.lexists(out):
        fail("%s already exists; a brief is never rewritten" % out)
    if not path.parent.is_dir():
        fail("the folder for %s does not exist" % out)
    temp = path.parent / (".%s.%d.tmp" % (path.name, os.getpid()))
    temp.write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
    try:
        os.link(temp, out)
    except FileExistsError:
        fail("%s already exists; a brief is never rewritten" % out)
    finally:
        temp.unlink()


def main():
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("--rules")
    ap.add_argument("--lens")
    ap.add_argument("--original-lens")
    ap.add_argument("--main-diff", action="store_true")
    ap.add_argument("--review", action="append", default=[])
    ap.add_argument("--review-text", action="append", default=[], type=utf8_text)
    ap.add_argument("--input", action="append", default=[])
    ap.add_argument("--diff", action="append", default=[])
    ap.add_argument("--fix-diff")
    ap.add_argument("--chain", action="store_true")
    ap.add_argument("--snapshot")
    ap.add_argument("--also", action="append", default=[])
    ap.add_argument("--also-text", action="append", default=[], type=utf8_text)
    ap.add_argument("--also-input", action="append", default=[])
    ap.add_argument("--template", action="append", default=[])
    ap.add_argument("--findings")
    ap.add_argument("--original-report", action="append", default=[])
    ap.add_argument("--ready", action="store_true")
    ap.add_argument("--paraphrase", choices=["spec", "plan"])
    ap.add_argument("--report")
    ap.add_argument("--spec")
    ap.add_argument("out")
    a = ap.parse_args()

    briefs = read(REFS / "reviewer-briefs.md")

    if a.ready:
        write(a.out, fenced_block(briefs, "The step 0 ready run"))
        return
    if a.paraphrase:
        if not a.report or not a.spec:
            fail("--paraphrase needs --report and --spec")
        check_inputs([a.report, a.spec])
        reference = {
            "spec": "the Request: line, the Clarifications and the Assumptions in .goldfish-inputs/%s" % os.path.basename(a.spec),
            "plan": ".goldfish-inputs/%s" % os.path.basename(a.spec),
        }[a.paraphrase]
        text = fenced_block(briefs, "The paraphrase check")
        text = fill(text, "<comprehension report>", os.path.basename(a.report))
        text = fill(text, "<the reference>", reference)
        write(a.out, text)
        return
    if not a.lens:
        fail("give --lens, --ready or --paraphrase")

    known = lenses(briefs)
    names = [n.strip() for n in a.lens.split(",")]
    originals = [n.strip() for n in a.original_lens.split(",")] if a.original_lens else []
    for n in names + originals:
        if n not in known:
            fail("no lens named %r; lenses: %s" % (n, ", ".join(sorted(known))))
    if len(set(names + originals)) != len(names + originals):
        fail("a lens is named twice")
    if "claim-check" in names:
        if (names != ["claim-check"] or not a.main_diff or a.diff or a.chain or a.also_input
                or len(a.input) != 1 or not os.path.basename(a.input[0]).endswith("-mutation-claims.md")):
            fail("claim-check needs its own reviewer, --main-diff and one supplemental *-mutation-claims.md --input")
    if "claim-check" in originals and originals != ["claim-check"]:
        fail("a claim-check re-check cannot include discovery lenses")
    if "verify" in names and names != ["verify"]:
        fail("a verifier brief has the verify lens alone")
    if "fix-recheck" in originals or "verify" in originals:
        fail("--original-lens names the lenses of the brief being re-checked")
    if COMPREHENSION & set(names + originals) and set(names + originals) - {"fix-recheck"} - COMPREHENSION:
        fail("a comprehension lens has a reviewer of its own: do not mix it with other lenses")
    if len(COMPREHENSION & set(names + originals)) > 1:
        fail("the spec and plan comprehension lenses each have a reviewer of their own")
    if a.findings and not ({"verify", "fix-recheck"} & set(names)):
        fail("--findings is for a fix re-check or a verifier")
    if ("fix-recheck" in names) != bool(originals):
        fail("--original-lens goes with the fix-recheck lens, and the fix-recheck lens needs it")
    if originals and names != ["fix-recheck"]:
        fail("a fix re-check brief has the fix-recheck lens alone, plus --original-lens")
    if not a.snapshot:
        fail("give --snapshot, the snapshot under review")
    check_inputs(a.input + a.also_input + a.original_report)
    if a.fix_diff and "fix-recheck" not in names:
        fail("--fix-diff is for a fix re-check")
    if a.original_report and "fix-recheck" not in names:
        fail("--original-report is for a fix re-check")
    if "fix-recheck" in names and not (a.findings and a.original_report):
        fail("a fix re-check needs --findings (the gate report) and --original-report")
    if "verify" in names and not a.findings:
        fail("a verifier needs --findings (the finding, word for word)")
    if "fix-recheck" in names and not a.fix_diff:
        fail("a fix re-check needs --fix-diff, the fix alone")
    if "done-tasks" in names + originals and not a.chain:
        fail("the done-tasks lens reads chain.txt: give --chain")
    for t in a.review_text + a.also_text:
        if "\n" in t or "\r" in t:
            fail("--review-text and --also-text take one line each")

    root = git("rev-parse", "--show-toplevel")
    if not root:
        fail("run brief.py inside the repository")
    root = os.path.realpath(root)
    if os.path.realpath(os.getcwd()) != root:
        fail("run brief.py from the repository root, %s" % root)
    snapshot_tree = tree_of(a.snapshot)
    rules_rel = from_root(root, a.rules or os.path.join(os.path.normpath(os.environ.get("SPEC_DIR", "specs")), "RULES.md"), snapshot_tree)
    rules_text = git("cat-file", "-p", "%s:%s" % (snapshot_tree, rules_rel))

    all_lenses = names + originals
    comprehension = bool(COMPREHENSION & set(all_lenses))
    standards = read(REFS / "engineering-standards.md")
    templates = read(REFS / "templates.md")

    text = fenced_block(briefs, "## Brief format")
    text = text.replace("<DIR>/RULES.md", rules_rel)

    review = []
    if a.main_diff:
        review.append("the change: run `git diff HEAD~1 HEAD`")
    review += [from_root(root, x, snapshot_tree) for x in a.review] + a.review_text
    for f in a.input:
        review.append(".goldfish-inputs/" + os.path.basename(f))

    def diff_item(d):
        left, dots, right = d.partition("..")
        if dots and not right:
            fail("--diff %s has nothing after .." % d)
        right_tree = tree_of(right) if right else snapshot_tree
        return ".goldfish-inputs/diff-%s-%s.txt" % (tree_of(left)[:12], right_tree[:12])

    review += [diff_item(d) for d in a.diff]
    if a.fix_diff:
        review.append(diff_item(a.fix_diff) + " (the fix alone)")
    if a.chain:
        review.append(".goldfish-inputs/chain.txt")
    if not review:
        fail("nothing to review: give --main-diff, --review, --review-text, --input or --diff")
    text = fill(text, """<the "Under review" items from the table below: repository paths, "the change: run `git diff HEAD~1 HEAD`" for the main diff, and input files as .goldfish-inputs/<name>, with " (the fix alone)" after a fix re-check's fix diff>\n""", items(review))

    also = [from_root(root, x, snapshot_tree) for x in a.also] + a.also_text + [".goldfish-inputs/" + os.path.basename(f) for f in a.also_input]
    text = fill(text, '- <the "Also give" items from the table below>\n', items(also))
    text = fill(text, "- Any repository file you need to prove a finding. (Leave this line out for a comprehension lens.)\n",
                "" if comprehension else "- Any repository file you need to prove a finding.\n")

    findings_slot = re.search(r"## Findings to check \(.*?\)\n(?:<.*>\n)+\n", text)
    if not findings_slot:
        fail("the brief template has no 'Findings to check' slot")
    findings = ""
    if a.findings:
        body = read(a.findings).rstrip("\n") + "\n"
        if set(PASTED) & set(body.splitlines()):
            fail("%s holds a line %s or %s" % (a.findings, PASTED[0], PASTED[1]))
        if "fix-recheck" in names:
            body = PASTED[0] + "\n" + body + PASTED[1] + "\n"
        if a.original_report:
            reports = joined([".goldfish-inputs/" + os.path.basename(r) for r in a.original_report])
            if len(a.original_report) == 1:
                body += "\nThe original reviewer's report is %s; check these entries match it.\n" % reports
            else:
                body += "\nThe original reviewers' reports are %s; check these entries match them.\n" % reports
        findings = "## Findings to check\n" + body + "\n"
    text = text[: findings_slot.start()] + FINDINGS + text[findings_slot.end():]

    lens_lines = "\n".join("- **%s**: %s" % (n, known[n]) for n in all_lenses)
    text = fill(text, "<each lens as \"- **<name>**: <text>\", word for word from this file; a fix re-check gives the fix-recheck lens, then the original brief's lenses>", lens_lines)

    numbers = sorted({n for lens in all_lenses for n in section_numbers(known[lens])})
    std = [standards_section(standards, n) for n in numbers]
    if not comprehension:
        rule = re.search(r"Lines in a template .*$", templates, re.M)
        if a.template and not rule:
            fail("templates.md no longer states how to read a template")
        std += ["The artifact %s must follow this template. %s\n\n%s" % (t, rule.group(0), artifact_template(templates, t)) for t in a.template]
    elif a.template:
        fail("a comprehension lens gets no template")
    std_slot = re.search(r"## Standards\n(?:<.*>\n)+\n", text)
    if not std_slot:
        fail("the brief template has no 'Standards' slot")
    text = text[: std_slot.start()] + ("## Standards\n" + "\n\n".join(std) + "\n\n" if std else "") + text[std_slot.end():]

    cmd_slot = re.search(r"## Commands\n<.*>\n\n", text)
    if not cmd_slot:
        fail("the brief template has no 'Commands' slot")
    commands = ""
    if not comprehension:
        section = top_sections(rules_text).get("Commands")
        if section is None:
            fail("%s has no Commands section" % rules_rel)
        commands = "## Commands\n" + section + "\n\n"
    text = text[: cmd_slot.start()] + commands + text[cmd_slot.end():]

    id_names = names if names != ["fix-recheck"] else names + originals
    ident = id_names[0] if len(id_names) == 1 else "<one of: %s>" % ", ".join(id_names)
    text = fill(text, "id: <lens name>-<n>", "id: %s-<n>" % ident)
    text = fill(text, FINDINGS, findings)

    write(a.out, text)


if __name__ == "__main__":
    main()
