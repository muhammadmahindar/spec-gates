#!/usr/bin/env bash
# Tests for scripts/snap.sh, scripts/goldfish.sh and scripts/brief.py. Needs bash, git, sha256sum or shasum, and python3; no network,
# no real Claude process (the reviewer is a stub). Run: bash tests/run.sh
set -uo pipefail

here=$(cd "$(dirname "$0")" && pwd)
S="$here/../scripts"
T=$(mktemp -d "${TMPDIR:-/tmp}/spec-gates-tests.XXXXXX")
T=$(cd "$T" && pwd -P)
trap 'rm -rf "$T"' EXIT
export TMPDIR="$T/tmp"
mkdir -p "$TMPDIR"
unset GOLDFISH_CMD GOLDFISH_SETTINGS GOLDFISH_KEEP SPEC_DIR
pass=0
failed=0

ok() { pass=$((pass + 1)); printf 'ok    %s\n' "$1"; }
bad() { failed=$((failed + 1)); printf 'FAIL  %s\n      %s\n' "$1" "$2"; }
check() { if [ "$2" = "$3" ]; then ok "$1"; else bad "$1" "expected [$3], got [$2]"; fi; }
contains() { case "$2" in *"$3"*) ok "$1" ;; *) bad "$1" "[$3] not in [$2]" ;; esac; }
lacks() { case "$2" in *"$3"*) bad "$1" "[$3] found in [$2]" ;; *) ok "$1" ;; esac; }
gi() { git -c user.name=t -c user.email=t@t -c commit.gpgsign=false "$@"; }
sha256() { if command -v sha256sum >/dev/null; then sha256sum; else shasum -a 256; fi | cut -d' ' -f1; }
sha() { sha256 < "$1"; }
alive() {
  local p
  p=$(cat "$T/child.pid" 2>/dev/null)
  [ -n "$p" ] || { echo missing; return; }
  if kill -0 "$p" 2>/dev/null; then echo alive; else echo dead; fi
}
wait_child() {
  local _
  for _ in $(seq 1 100); do [ -s "$T/child.pid" ] && return 0; sleep 0.2; done
  bad "$1" "the reviewer or setup never started"
  return 1
}
body() { awk 'NR > 1 { print prev } { prev = $0 }' "$1"; }
chain_breaks() {
  local l=$1 n i b=0
  n=$(wc -l < "$l")
  for i in $(seq 2 "$n"); do
    [ "$(head -n $((i - 1)) "$l" | sha256)" = "$(sed -n "${i}p" "$l" | cut -f16)" ] || b=$((b + 1))
  done
  echo "$b"
}

new_repo() {
  rm -rf "$T/repo"
  mkdir -p "$T/repo" && cd "$T/repo" || exit 1
  git init -q
  echo a > a.txt
  printf 'ignored.txt\n' > .gitignore
  mkdir -p specs/001-x/reviews
  echo plan > specs/001-x/plan.md
  echo note > specs/001-x/status.md
  echo verdict > specs/001-x/done.md
  echo report > specs/001-x/reviews/r1.md
  gi add -A && gi commit -qm init
}

cat > "$T/stub.sh" <<EOF
#!/usr/bin/env bash
if [[ "\$*" == *'auth status --json' ]]; then
  printf '%s\\n' '{"loggedIn":true,"authMethod":"claude.ai","apiProvider":"firstParty","subscriptionType":"pro"}'
  exit 0
fi
cat > "\$PWD/.brief-seen"
mode=\$(cat "$T/mode" 2>/dev/null)
case "\$mode" in
  env) env | cut -d= -f1 | sort | tr '\n' ' ' ;;
  path) echo "\$PATH" ;;
  args) echo "\$@" ;;
  git) git log --format=%s | tr '\n' ' '; echo; git diff --name-only HEAD~1 HEAD | tr '\n' ' ' ;;
  status) git status --porcelain | tr '\n' ' '; echo clean ;;
  files) find . -path ./.git -prune -o -type f -print | sort | tr '\n' ' ' ;;
  setup) cat .goldfish-inputs/setup.log ;;
  diffs) cat .goldfish-inputs/diff-*.txt ;;
  chain) cat .goldfish-inputs/chain.txt ;;
  perm) ls -ld .. | cut -c1-10 ;;
  brief) cat .brief-seen ;;
  ready) printf '%s' ready ;;
  notready) printf '%s' 'Not ready' ;;
  extra) echo ready; printf '%s' 'No tools available' ;;
  parentcwd) lsof -a -p "\$PPID" -d cwd -Fn | sed -n 's/^n//p' ;;
  leftover) sleep 300 >/dev/null 2>&1 & echo \$! > "$T/child.pid"; echo report ;;
  orphan) sleep 300 & echo \$! > "$T/child.pid"; sleep 60 ;;
  trapterm) trap 'echo PARTIAL; exit 0' TERM; sleep 60 & echo \$! > "$T/child.pid"; wait ;;
  ignoreterm) trap '' TERM; sleep 60 ;;
  decorated) echo report; echo; echo '**END OF REVIEW.**'; exit 0 ;;
  noend) echo report cut short; exit 0 ;;
  onlyend) echo 'END OF REVIEW'; exit 0 ;;
  empty) exit 0 ;;
  expired) exit 124 ;;
  *) echo report ;;
esac
printf '\nEND OF REVIEW\n'
EOF
chmod +x "$T/stub.sh"
mode() { echo "$1" > "$T/mode"; rm -f "$T/child.pid"; }
gf() { GOLDFISH_CMD="$T/stub.sh" "$S/goldfish.sh" "$@"; }
conf_snap() { printf '%s\n' "$@" > specs/goldfish.conf; "$S/snap.sh" take; rm -f specs/goldfish.conf; }
last_row() { awk -F'\t' -v r="$1" '$2 == r' "$(dirname "$1")/goldfish-runs.tsv" | tail -n 1 | cut -f"$2"; }

echo "== snap.sh"
new_repo
base=$("$S/snap.sh" take)
check "take leaves the index alone" "$(git status --porcelain)" ""
echo b > b.txt
echo a2 > a.txt
echo secret > ignored.txt
echo note2 > specs/001-x/status.md
echo verdict2 > specs/001-x/done.md
echo report2 > specs/001-x/reviews/r1.md
now=$("$S/snap.sh" take)
check "names skips status.md, done.md, reviews and ignored files" "$("$S/snap.sh" names "$base" "$now" | tr '\n' ' ')" "a.txt b.txt "
check "names with a path shows status.md" "$("$S/snap.sh" names "$base" "$now" -- specs/001-x/status.md)" "specs/001-x/status.md"
check "SPEC_DIR moves the exclusions" "$(SPEC_DIR=other "$S/snap.sh" names "$base" "$now" | tr '\n' ' ')" "a.txt b.txt specs/001-x/done.md specs/001-x/reviews/r1.md specs/001-x/status.md "
check "SPEC_DIR with a trailing slash means the same folder" "$(SPEC_DIR=specs/ "$S/snap.sh" names "$base" "$now" | tr '\n' ' ')" "a.txt b.txt "
contains "diff shows content" "$("$S/snap.sh" diff "$base" "$now")" "+a2"
printf 'x\000y\n' > nul.bin; nsnap=$("$S/snap.sh" take)
check "diff keeps NUL bytes of binary files" "$("$S/snap.sh" diff "$now" "$nsnap" -- nul.bin | tr -dc '\000' | wc -c | tr -d ' ')" "1"
rm -f nul.bin
contains "empty diff warns" "$("$S/snap.sh" diff "$now" "$now" 2>&1)" "empty diff"
git gc -q --prune=now 2>/dev/null
check "snapshots survive git gc" "$(git cat-file -t "$base")" "tree"
git update-index --skip-worktree a.txt
echo a3 > a.txt
contains "take sees skip-worktree edits" "$("$S/snap.sh" names "$base" | tr '\n' ' ')" "a.txt"
git update-index --no-skip-worktree a.txt
git update-index --assume-unchanged a.txt
echo a4 > a.txt
check "take sees assume-unchanged edits" "$(git cat-file -p "$("$S/snap.sh" take):a.txt")" "a4"
git update-index --no-assume-unchanged a.txt
echo a3 > a.txt
o=$("$S/snap.sh" overlay "$base" b.txt)
check "overlay takes only the given path" "$("$S/snap.sh" names "$base" "$o" | tr '\n' ' ')" "b.txt "
check "overlay with an empty stdin list returns the snapshot unchanged" "$("$S/snap.sh" overlay "$base" - < /dev/null)" "$base"
check "names with an empty stdin list prints nothing" "$("$S/snap.sh" names "$base" -- - < /dev/null)" ""
printf '\000\001bin' > img.bin
p=$("$S/snap.sh" take)
"$S/snap.sh" restore "$base" a.txt b.txt img.bin
check "restore returns paths to the snapshot" "$(cat a.txt; [ -e b.txt ] && echo b-left; [ -e img.bin ] && echo img-left)" "a"
printf 'a.txt\nb.txt\nimg.bin\n' | "$S/snap.sh" restore "$p" -
printf '\000\001bin' > "$T/img.expected"
if cmp -s img.bin "$T/img.expected"; then ok "restore reads paths from stdin and brings binary files back exactly"; else bad "restore reads paths from stdin and brings binary files back exactly" "bytes differ"; fi
check "restore touches nothing else" "$(cat specs/001-x/status.md)" "note2"
"$S/snap.sh" restore "$base" - < /dev/null
check "restore with an empty stdin list changes nothing" "$?:$(cat a.txt)" "0:a3"
out=$("$S/snap.sh" restore "$base" a.txt nope.txt 2>&1)
check "restore refuses a path that matches nothing, changing nothing" "$?:$(cat a.txt)" "1:a3"
contains "restore names the path that matched nothing" "$out" "nope.txt"
ln -s nowhere dangling
"$S/snap.sh" restore "$base" dangling
check "restore removes a dangling symlink the snapshot lacks" "$?:$([ -L dangling ] && echo left)" "0:"
echo stub > "$T/stub.txt"
s=$("$S/snap.sh" put "$base" src/f.txt "$T/stub.txt")
check "put places a file's content at a path" "$(git cat-file -p "$s:src/f.txt"):$("$S/snap.sh" names "$base" "$s")" "stub:src/f.txt"
chmod +x "$T/stub.txt"
s=$("$S/snap.sh" put "$base" src/f.sh "$T/stub.txt")
check "put keeps the executable bit" "$(git ls-tree "$s" -- src/f.sh | cut -d' ' -f1)" "100755"
"$S/snap.sh" export "$now" "$T/exp"
check "export drops reviews, status.md, done.md and ignored files" "$(cd "$T/exp" && find . -type f | sort | tr '\n' ' ')" "./.gitignore ./a.txt ./b.txt ./specs/001-x/plan.md "
SPEC_DIR=other "$S/snap.sh" export "$now" "$T/exp5"
check "export drops review files only under SPEC_DIR" "$(cd "$T/exp5" && find specs -type f | sort | tr '\n' ' ')" "specs/001-x/done.md specs/001-x/plan.md specs/001-x/reviews/r1.md specs/001-x/status.md "
mkdir -p "$T/exp2" && echo x > "$T/exp2/x"
"$S/snap.sh" export "$now" "$T/exp2" 2>/dev/null
check "export refuses a folder with files in it" "$?" "2"
mkdir -p "$T/exp4/.git"
"$S/snap.sh" export "$now" "$T/exp4" 2>/dev/null
check "export accepts a folder holding only .git" "$?:$(cat "$T/exp4/b.txt")" "0:b"
mkdir -p specs/001-x/notes/reviews && echo hint > specs/001-x/notes/reviews/hint.md
d=$("$S/snap.sh" take)
check "names shows deeper files that export keeps" "$("$S/snap.sh" names "$now" "$d" | tr '\n' ' ')" "a.txt img.bin specs/001-x/notes/reviews/hint.md "
check "release lets git gc prune snapshots" "$("$S/snap.sh" release; git gc -q --prune=now 2>/dev/null; git cat-file -t "$d" 2>/dev/null || echo pruned)" "pruned"

new_repo
r0=$("$S/snap.sh" take)
git mv a.txt c.txt
check "names shows a rename as both paths" "$("$S/snap.sh" names "$r0" | tr '\n' ' ')" "a.txt c.txt "
check "files lists added and changed files, not deleted ones" "$("$S/snap.sh" files "$r0" | tr '\n' ' ')" "c.txt "
"$S/snap.sh" names "$r0" | "$S/snap.sh" restore "$r0" -
check "restore undoes a rename" "$(cat a.txt; [ -e c.txt ] && echo c-left)" "a"

new_repo
mkdir -p 'app/[id]' app/i
echo v1 > 'app/[id]/page.tsx'; echo v1 > app/i/page.tsx
b1=$("$S/snap.sh" take)
echo v2 > 'app/[id]/page.tsx'; echo v2 > app/i/page.tsx
check "names takes a bracketed path literally" "$("$S/snap.sh" names "$b1" -- 'app/[id]/page.tsx')" "app/[id]/page.tsx"
o=$("$S/snap.sh" overlay "$b1" 'app/[id]/page.tsx')
check "overlay takes a bracketed path literally" "$("$S/snap.sh" names "$b1" "$o")" "app/[id]/page.tsx"
"$S/snap.sh" restore "$b1" 'app/[id]/page.tsx'
check "restore takes a bracketed path literally" "$(cat 'app/[id]/page.tsx') $(cat app/i/page.tsx)" "v1 v2"

new_repo
printf 'one\ntwo\nthree\nfour\nfive\n' > m.txt
echo gone > d.txt
echo kept > k.txt
echo w1 > w.txt
o=$("$S/snap.sh" take)
printf 'ONE\ntwo\nthree\nfour\nfive\n' > m.txt
rm d.txt k.txt
echo new > n.txt
printf '#!/bin/sh\n' > x.sh && chmod +x x.sh
ln -s a.txt l.txt
echo w2 > w.txt
t=$("$S/snap.sh" take)
"$S/snap.sh" restore "$o" m.txt d.txt k.txt n.txt x.sh l.txt w.txt
printf 'one\ntwo\nthree\nfour\nFIVE\n' > m.txt
echo changed > k.txt
rm w.txt && ln -s a.txt w.txt
out=$("$S/snap.sh" merge "$o" "$t" m.txt d.txt n.txt x.sh l.txt k.txt w.txt 2>&1)
check "merge keeps later edits and applies the change" "$(tr '\n' ' ' < m.txt)" "ONE two three four FIVE "
check "merge adds new files and deletes untouched ones" "$(cat n.txt; [ -e d.txt ] && echo d-left)" "new"
check "merge keeps the executable bit of a new file" "$([ -x x.sh ] && echo exec)" "exec"
contains "merge leaves a symlink to the user" "$out" "l.txt: not a regular file"
check "merge does not write the symlink" "$([ -e l.txt ] || [ -L l.txt ] && echo there)" ""
contains "merge leaves a working-tree symlink alone" "$out" "w.txt: not a regular file"
check "merge does not write through the working-tree symlink" "$(cat a.txt)" "a"
contains "merge reports a file deleted there but changed here" "$out" "k.txt: deleted in"
check "merge keeps the changed file" "$(cat k.txt)" "changed"
check "merge with an empty stdin list changes nothing" "$("$S/snap.sh" merge "$o" "$t" - < /dev/null; echo "$?")" "0"
"$S/snap.sh" restore "$o" m.txt
printf 'uno\ntwo\nthree\nfour\nfive\n' > m.txt
out=$("$S/snap.sh" merge "$o" "$t" - <<< "m.txt" 2>&1)
check "merge reports a conflict and exits 1" "$?" "1"
contains "merge names the conflicting file" "$out" "m.txt: conflict markers written"

new_repo
printf '*.txt text eol=crlf\n' > .gitattributes
o=$("$S/snap.sh" take 2>/dev/null)
echo new > e.txt
t=$("$S/snap.sh" take 2>/dev/null)
rm e.txt
"$S/snap.sh" merge "$o" "$t" e.txt
check "merge writes a file the way a checkout would (line-ending rules)" "$(cat -v e.txt)" "new^M"

new_repo
echo run > m.sh
o=$("$S/snap.sh" take 2>/dev/null)
chmod +x m.sh
t=$("$S/snap.sh" take 2>/dev/null)
chmod -x m.sh
"$S/snap.sh" merge "$o" "$t" m.sh
check "merge applies a change of only the executable bit" "$([ -x m.sh ] && echo exec)" "exec"
printf '1\n2\n3\n' > k.sh; o=$("$S/snap.sh" take 2>/dev/null)
printf '1\n2\nTHREE\n' > k.sh; t=$("$S/snap.sh" take 2>/dev/null)
printf 'ONE\n2\n3\n' > k.sh; chmod +x k.sh
"$S/snap.sh" merge "$o" "$t" k.sh
check "merge keeps an executable bit set only here" "$?:$([ -x k.sh ] && echo exec):$(tr '\n' ' ' < k.sh)" "0:exec:ONE 2 THREE "
printf '1\n2\n3\n' > k.sh
"$S/snap.sh" merge "$o" "$t" k.sh
check "merge keeps the local executable bit when it writes the new content" "$([ -x k.sh ] && echo exec)" "exec"
printf 'q\n' > 'q"t.txt'
check "names refuses a path a line list cannot carry" "$("$S/snap.sh" names "$o" >/dev/null 2>&1; echo $?)" "1"
rm -f 'q"t.txt'

rm -rf "$T/sub" && mkdir "$T/sub" && (cd "$T/sub" && git init -q && echo v1 > lib.txt && gi add -A && gi commit -qm one && echo v2 > lib.txt && gi commit -qam two)
new_repo
gi -c protocol.file.allow=always submodule add -q "$T/sub" sm >/dev/null 2>&1 && gi commit -qm sub
(cd sm && git checkout -q HEAD~1)
s0=$("$S/snap.sh" take)
(cd sm && git checkout -q -)
s2=$("$S/snap.sh" take)
contains "diff warns when a submodule commit changed" "$("$S/snap.sh" diff "$s0" "$s2" 2>&1)" "submodule changed: sm"
echo v3 > sm/lib.txt
contains "diff warns about edits inside a submodule" "$("$S/snap.sh" diff "$s2" "$s2" 2>&1)" "submodule has uncommitted changes: sm"
"$S/snap.sh" export "$s0" "$T/exp3"
check "export fills a submodule at its recorded commit" "$(cat "$T/exp3/sm/lib.txt")" "v1"

echo "== goldfish.sh"
new_repo
base=$("$S/snap.sh" take)
echo b > b.txt
snap=$("$S/snap.sh" take)
R=specs/001-x/reviews
echo "the brief" > $R/r-brief.md
echo "the brief, with .goldfish-inputs/out.txt" > $R/in-brief.md
mkdir -p d1 d2 && echo one > d1/out.txt && echo two > d2/out.txt

mode brief
gf $R/r-brief.md $R/first.md "$snap" 2>/dev/null
check "a review before any ready run is refused" "$?:$([ -e $R/first.md ] && echo report)" "2:"
python3 "$S/brief.py" --ready $R/0-ready-brief.md
mode ready
gf $R/0-ready-brief.md $R/0-ready-setup.md "$snap" >/dev/null 2>&1
check "a ready call has to skip setup" "$?" "2"
gf --no-setup --base "$base" $R/0-ready-brief.md $R/0-ready-base.md "$snap" >/dev/null 2>&1
check "a ready call has no base" "$?" "2"
gf --no-setup $R/r-brief.md $R/0-ready-other.md "$snap" >/dev/null 2>&1
check "a ready call uses only the ready brief" "$?" "2"
mode notready
gf --no-setup $R/0-ready-brief.md $R/0-ready-bad.md "$snap" >/dev/null 2>&1
check "a complete but negative readiness answer fails" "$?:$(last_row $R/0-ready-bad.md 3)" "1:not-ready"
check "a bad ready answer is kept for diagnosis" "$(< $R/0-ready-bad.md.incomplete)" "$(printf 'Not ready\nEND OF REVIEW')"
mode extra
gf --no-setup $R/0-ready-brief.md $R/0-ready-extra.md "$snap" >/dev/null 2>&1
check "ready with extra text does not count" "$?:$(last_row $R/0-ready-extra.md 3)" "1:not-ready"
gf $R/r-brief.md $R/after-bad-ready.md "$snap" >/dev/null 2>&1
check "a failed handshake cannot unlock the next gate" "$?" "2"
mode ready
gf --no-setup $R/0-ready-brief.md $R/0-ready-report.md "$snap" >/dev/null 2>&1
check "a ready run needs no earlier ready run" "$(last_row $R/0-ready-report.md 3)" "ok"
mode brief
gf $R/r-brief.md $R/r-report.md "$snap" >/dev/null 2>&1
check "relative brief and report paths work" "$(body $R/r-report.md)" "the brief"
gf $R/r-brief.md $R/r-report.md "$snap" 2>/dev/null
check "an existing report is refused" "$?" "2"
rm $R/r-report.md
gf $R/r-brief.md $R/r-report.md "$snap" 2>/dev/null
check "an existing report log is refused" "$?" "2"
gf $R/r-brief.md "$T/outside.md" "$snap" 2>/dev/null
check "a report outside a reviews folder is refused" "$?:$([ -e "$T/outside.md" ] && echo report)" "2:"
mkdir -p src
SPEC_DIR=src gf $R/r-brief.md $R/wrong-dir.md "$snap" 2>/dev/null
check "a report outside SPEC_DIR is refused, so a wrong SPEC_DIR cannot leak reviews" "$?" "2"
rmdir src
check "the ledger starts with a header" "$(head -n 1 $R/goldfish-runs.tsv | cut -f1,3,6,7,16)" "$(printf 'time\tresult\tinputs_sha256\tsnapshot\tledger_sha256_before')"
check "the ledger records the report, result, resolved snapshot, base and specs folder" "$(last_row $R/0-ready-report.md 2,3,7,8,9)" "$(printf '%s\tok\t%s\tnone\tspecs' $R/0-ready-report.md "$snap")"
check "the ledger records the brief's sha256" "$(last_row $R/0-ready-report.md 5)" "$(sha $R/0-ready-brief.md)"
check "the ledger records the command's sha256" "$(last_row $R/0-ready-report.md 14)" "$(sha "$T/stub.sh")"
gf $R/r-brief.md $R/head.md HEAD >/dev/null 2>&1
check "a commit name is logged as its tree" "$(last_row $R/head.md 7)" "$(git rev-parse 'HEAD^{tree}')"
check "the ledger records the report's sha256" "$(last_row $R/head.md 4)" "$(sha $R/head.md)"
gf $R/in-brief.md $R/inputs.md "$snap" d1/out.txt >/dev/null 2>&1
check "the ledger records the sha256 of the log's input lines" "$(last_row $R/inputs.md 6)" "$(grep -E '^== (input|diff|chain):' $R/inputs.md.log | sha256)"
SPEC_DIR=specs/ gf $R/r-brief.md $R/slash.md "$snap" >/dev/null 2>&1
check "SPEC_DIR with a trailing slash is recorded without it" "$(last_row $R/slash.md 3,9)" "$(printf 'ok\tspecs')"
mkdir -p nope/001/reviews
SPEC_DIR=nope GOLDFISH_CMD="$T/stub.sh" "$S/goldfish.sh" $R/r-brief.md nope/001/reviews/0-ready-x.md "$snap" 2>/dev/null
check "a snapshot without the SPEC_DIR folder is refused" "$?:$([ -e nope/001/reviews/0-ready-x.md ] && echo report)" "2:"
rm -rf nope
mkdir -p tools && cp "$T/stub.sh" tools/stub.sh
GOLDFISH_CMD=tools/stub.sh "$S/goldfish.sh" $R/r-brief.md $R/relcmd.md "$snap" >/dev/null 2>&1
check "a relative GOLDFISH_CMD works" "$(last_row $R/relcmd.md 3)" "ok"
rm -rf tools

mode brief
cp $R/r-brief.md "$T/brief-orig"
c=$(conf_snap "SETUP=echo changed > \"\$GOLDFISH_MAIN/$R/r-brief.md\"")
gf $R/r-brief.md $R/rewrite.md "$c" >/dev/null 2>&1
check "the reviewer reads the brief that was hashed, even if the original changes" "$(body $R/rewrite.md):$(last_row $R/rewrite.md 5)" "the brief:$(sha "$T/brief-orig")"
cp "$T/brief-orig" $R/r-brief.md
gf $R/r-brief.md $R/tamper.md "$(conf_snap 'SETUP=echo hint >> ../brief.md')" 2>/dev/null
check "a setup that edits the copied brief stops the run" "$?:$(last_row $R/tamper.md 3)" "1:tampered"

mode decorated
gf $R/r-brief.md $R/decorated.md "$snap" >/dev/null 2>&1
check "an END OF REVIEW line with markdown decoration is accepted" "$(last_row $R/decorated.md 3)" "ok"
mode noend
gf $R/r-brief.md $R/noend.md "$snap" 2>/dev/null
check "an answer without END OF REVIEW is not a review" "$?:$(cut -c1-18 $R/noend.md):$(last_row $R/noend.md 3)" "1:REVIEW DID NOT RUN:incomplete"
check "an answer without END OF REVIEW is kept aside" "$(cat $R/noend.md.incomplete)" "report cut short"
mode onlyend
gf $R/r-brief.md $R/onlyend.md "$snap" 2>/dev/null
check "an answer of only END OF REVIEW is not a review" "$?:$(last_row $R/onlyend.md 3)" "1:empty"

mode git
gf --base "$base" $R/r-brief.md $R/git.md "$snap" >/dev/null 2>&1
check "--base gives a two-commit copy with the change on top" "$(body $R/git.md)" "$(printf 'reviewed base \nb.txt ')"
check "the ledger records the resolved base" "$(last_row $R/git.md 8)" "$(git rev-parse "$base^{tree}")"
echo forced > "$T/forced.txt"
fsnap=$("$S/snap.sh" put "$snap" ignored.txt "$T/forced.txt")
gf --base "$base" $R/r-brief.md $R/forced.md "$fsnap" >/dev/null 2>&1
contains "the copy keeps snapshot files that .gitignore names" "$(body $R/forced.md)" "ignored.txt"
mkdir -p "$T/tpl/hooks" && printf '#!/bin/sh\nexit 1\n' > "$T/tpl/hooks/pre-commit" && chmod +x "$T/tpl/hooks/pre-commit"
GIT_TEMPLATE_DIR="$T/tpl" gf --base "$base" $R/r-brief.md $R/hooks.md "$snap" >/dev/null 2>&1
check "git hooks do not run in the copy" "$(last_row $R/hooks.md 3)" "ok"

mode files
gf $R/in-brief.md $R/files.md "$snap" d1/out.txt >/dev/null 2>&1
check "the copy holds inputs and setup.log, not reviews, status.md or done.md" "$(body $R/files.md)" "./.brief-seen ./.gitignore ./.goldfish-inputs/out.txt ./.goldfish-inputs/setup.log ./a.txt ./b.txt ./specs/001-x/plan.md "
echo spaced > "$T/my input.txt"
echo "the brief, with .goldfish-inputs/my input.txt" > $R/sp-brief.md
gf $R/sp-brief.md $R/spaced.md "$snap" "$T/my input.txt" 2>/dev/null
check "an input name holding a space is refused" "$?" "2"
mode status
gf $R/in-brief.md $R/status-mode.md "$snap" d1/out.txt >/dev/null 2>&1
check "inputs are not part of the copy's git status" "$(body $R/status-mode.md)" "?? .brief-seen clean"
gf $R/in-brief.md $R/dup.md "$snap" d1/out.txt d2/out.txt 2>/dev/null
check "two inputs with the same name are refused" "$?" "2"
gf $R/in-brief.md $R/unsent.md "$snap" 2>/dev/null
check "a brief that names an input the run does not provide is refused" "$?:$([ -e $R/unsent.md ] && echo report)" "2:"
echo "see .goldfish-inputs/out.txt and .goldfish-inputs/out.txt.bak" > $R/prefix-brief.md
gf $R/prefix-brief.md $R/prefix.md "$snap" d1/out.txt 2>/dev/null
check "a longer name that starts with a provided input's name is still checked" "$?" "2"
gf $R/r-brief.md $R/unnamed.md "$snap" d1/out.txt 2>/dev/null
check "an input the brief does not name is refused" "$?:$([ -e $R/unnamed.md ] && echo report)" "2:"
echo x > "$T/out.txt.log"
echo "see .goldfish-inputs/out.txt.log" > $R/log-brief.md
gf $R/log-brief.md $R/prefix-named.md "$snap" d1/out.txt "$T/out.txt.log" 2>/dev/null
check "naming a longer input does not count as naming a shorter one it starts with" "$?" "2"
echo "see .goldfish-inputs/report(1).md" > $R/paren-brief.md
gf $R/paren-brief.md $R/paren.md "$snap" 2>/dev/null
check "an unprovided name with characters outside the usual set is refused" "$?" "2"
echo "see .goldfish-inputs/chain.txt" > $R/chain-brief.md
gf --no-setup $R/chain-brief.md $R/nochain.md "$snap" 2>/dev/null
check "a brief that names chain.txt without --chain is refused" "$?" "2"
echo "see .goldfish-inputs/diff-$(git rev-parse "$base^{tree}" | cut -c1-12)-$(git rev-parse "$snap^{tree}" | cut -c1-12).txt." > $R/diff-brief.md
gf --no-setup --diff "$base" $R/diff-brief.md $R/named-diff.md "$snap" >/dev/null 2>&1
check "a brief may name the diff a --diff writes, even before a full stop" "$(last_row $R/named-diff.md 3)" "ok"
gf --no-setup --diff "$snap" $R/diff-brief.md $R/wrong-diff.md "$snap" 2>/dev/null
check "a brief that names a diff the run does not write is refused" "$?" "2"
gf --no-setup --diff "$base" $R/r-brief.md $R/unnamed-diff.md "$snap" 2>/dev/null
check "a diff the brief does not name is refused" "$?" "2"
printf 'x\t%s\n' "$base" > "$T/one-chain.tsv"
gf --no-setup --chain "$T/one-chain.tsv" $R/r-brief.md $R/unnamed-chain.md "$snap" 2>/dev/null
check "a chain the brief does not name is refused" "$?" "2"
printf 'the brief\n## Findings to check\nBEGIN PASTED GATE REPORT\nold: .goldfish-inputs/diff-000000000000-111111111111.txt\nEND PASTED GATE REPORT\n## Your lens\n- x\n' > $R/pasted-brief.md
gf --no-setup $R/pasted-brief.md $R/pasted.md "$snap" >/dev/null 2>&1
check "names between the pasted-report lines may cite earlier runs' files" "$(last_row $R/pasted.md 3)" "ok"
printf 'the brief\n## Findings to check\nBEGIN PASTED GATE REPORT\nold\nEND PASTED GATE REPORT\nThe original report is .goldfish-inputs/r1-report.md\n' > $R/after-brief.md
gf --no-setup $R/after-brief.md $R/after.md "$snap" 2>/dev/null
check "names after the pasted report, in the same section, are checked again" "$?" "2"
echo "## Findings to check" > $R/nomark-brief.md; echo "see .goldfish-inputs/diff-000000000000-111111111111.txt" >> $R/nomark-brief.md
gf --no-setup $R/nomark-brief.md $R/nomark.md "$snap" 2>/dev/null
check "a verifier's finding, with no pasted-report lines, is checked" "$?" "2"
printf 'the brief\nBEGIN PASTED GATE REPORT\nsee .goldfish-inputs/out.txt\nEND PASTED GATE REPORT\n' > $R/onlypasted-brief.md
gf --no-setup $R/onlypasted-brief.md $R/onlypasted.md "$snap" d1/out.txt 2>/dev/null
check "an input named only inside the pasted report is not named" "$?" "2"
k=0
for tail in '~1.md' '(1).md' ' v2.md' '...' '#L42' '—line 4' ':42'; do
  k=$((k + 1))
  printf 'read .goldfish-inputs/out.txt%s\n' "$tail" > $R/tail-brief.md
  gf --no-setup $R/tail-brief.md "$R/tail-$k.md" "$snap" d1/out.txt >/dev/null 2>&1
  r=$?
  check "after a provided name, [$tail] ends the name" "$r" "0"
done
# shellcheck disable=SC2016  # the backticks are literal text in the brief
printf 'where: .goldfish-inputs/out.txt:42\n| .goldfish-inputs/out.txt| row |\n' > $R/cite-brief.md
gf --no-setup $R/cite-brief.md $R/cite.md "$snap" d1/out.txt >/dev/null 2>&1
check "a name cited as name:line or in a table cell counts as named" "$(last_row $R/cite.md 3)" "ok"
printf 'where: .goldfish-inputs/out.txt and .goldfish-inputs/gone.txt:42\n' > $R/gone-brief.md
contains "an unprovided name cited as name:line is refused by its name" "$(gf --no-setup $R/gone-brief.md $R/gone.md "$snap" d1/out.txt 2>&1)" "names .goldfish-inputs/gone.txt, which"
mkdir -p "$T/br" && echo b > "$T/br/report[1].md"
printf 'read .goldfish-inputs/report[1].md\n' > $R/bracket-brief.md
gf --no-setup $R/bracket-brief.md $R/bracket.md "$snap" "$T/br/report[1].md" 2>/dev/null
check "an input name holding [ ] is refused" "$?" "2"
printf 'see .goldfish-inputs/out.txt; the template says .goldfish-inputs/<name>; and *.goldfish-inputs/gone.md*\n' > $R/ph-brief.md
contains "a placeholder is skipped, and an italic unprovided name is still caught" "$(gf --no-setup $R/ph-brief.md $R/ph.md "$snap" d1/out.txt 2>&1)" "names .goldfish-inputs/gone.md, which"
# shellcheck disable=SC2016  # the backticks are literal text in the brief
printf -- '- Lint: `ruff check --extend-exclude .goldfish-inputs/,build .`\nread .goldfish-inputs/out.txt\n' > $R/comma-brief.md
gf --no-setup $R/comma-brief.md $R/comma.md "$snap" d1/out.txt >/dev/null 2>&1
check "the folder itself in a comma list is not a name" "$(last_row $R/comma.md 3)" "ok"
# shellcheck disable=SC2016  # the backticks are literal text in the brief
printf 'read .goldfish-inputs/out.txt, then run `lint --exclude .goldfish-inputs/0-baseline-*`\n' > $R/glob2-brief.md
gf --no-setup $R/glob2-brief.md $R/glob2.md "$snap" d1/out.txt >/dev/null 2>&1
check "a glob ending in * is a pattern, not a name" "$(last_row $R/glob2.md 3)" "ok"
gf --no-setup $R/r-brief.md "$PWD/$R/absreport.md" "$snap" >/dev/null 2>&1
check "the ledger records a report given by absolute path from the repository root" "$(last_row $R/absreport.md 3)" "ok"
# shellcheck disable=SC2016  # the backticks are literal text in the brief
printf 'read .goldfish-inputs/out.txt, then run `lint --exclude .goldfish-inputs/*.py`\n' > $R/glob-brief.md
gf --no-setup $R/glob-brief.md $R/glob.md "$snap" d1/out.txt >/dev/null 2>&1
check "a glob under .goldfish-inputs/ is a pattern, not a name" "$(last_row $R/glob.md 3)" "ok"
echo "- the change: run \`git diff HEAD~1 HEAD\`" > $R/main-brief.md
gf --no-setup $R/main-brief.md $R/nobase.md "$snap" 2>/dev/null
check "a brief that asks for the main diff without --base is refused" "$?" "2"
echo x > "$T/Notes.md"; mkdir -p "$T/lc" && echo y > "$T/lc/notes.md"
echo "see .goldfish-inputs/Notes.md and .goldfish-inputs/notes.md" > $R/case-brief.md
gf --no-setup $R/case-brief.md $R/case.md "$snap" "$T/Notes.md" "$T/lc/notes.md" 2>/dev/null
check "input names that differ only in case are refused" "$?" "2"
up=$(printf '\303\211.md'); low=$(printf '\303\251.md')
mkdir -p "$T/u1" "$T/u2"; echo one > "$T/u1/$up"; echo two > "$T/u2/$low"
echo "see .goldfish-inputs/$up" > $R/u-brief.md
gf --no-setup $R/u-brief.md $R/u.md "$snap" "$T/u1/$up" 2>/dev/null
check "a non-ASCII input name is refused" "$?" "2"
CDPATH=. gf --no-setup $R/r-brief.md $R/cdpath.md "$snap" >/dev/null 2>&1
check "an exported CDPATH does not break goldfish.sh" "$(last_row $R/cdpath.md 3)" "ok"
for name in setup.log chain.txt diff-x.txt; do
  echo x > "$T/$name"
  gf $R/r-brief.md "$R/res-$name.md" "$snap" "$T/$name" 2>/dev/null
  check "the input name $name is reserved" "$?" "2"
done
mode perm
gf $R/r-brief.md $R/perm.md "$snap" >/dev/null 2>&1
check "the scratch folder is private" "$(body $R/perm.md)" "drwx------"
if command -v lsof >/dev/null; then
  mode parentcwd
  gf $R/r-brief.md $R/cwd.md "$snap" >/dev/null 2>&1
  check "goldfish.sh leaves the main working tree before the reviewer starts" "$(body $R/cwd.md)" "/"
fi
mode leftover
gf $R/r-brief.md $R/leftover.md "$snap" >/dev/null 2>&1
sleep 1
check "a process the reviewer leaves behind is stopped" "$(last_row $R/leftover.md 3):$(alive)" "ok:dead"

mode diffs
gf --diff "$base" --no-setup $R/diff-brief.md $R/diffs.md "$snap" >/dev/null 2>&1
contains "--diff writes the diff between recorded snapshots" "$(cat $R/diffs.md)" "+++ b/b.txt"
echo "see .goldfish-inputs/diff-$(git rev-parse "$snap^{tree}" | cut -c1-12)-$(git rev-parse "$base^{tree}" | cut -c1-12).txt" > $R/rev-brief.md
gf --diff "$snap..$base" --no-setup $R/rev-brief.md $R/diffs-rev.md "$snap" >/dev/null 2>&1
contains "--diff A..B diffs from A to B" "$(cat $R/diffs-rev.md)" "deleted file mode"

mode chain
c1=$("$S/snap.sh" overlay "$base" b.txt)
printf 'spec\t%s\nplan\t%s\n' "$base" "$c1" > "$T/chain.tsv"
gf --chain "$T/chain.tsv" --no-setup $R/chain-brief.md $R/chain.md "$snap" >/dev/null 2>&1
check "--chain lists each snapshot and the paths changed since the one before" "$(body $R/chain.md)" "$(printf 'spec %s\nplan %s\n    changed: b.txt' "$(git rev-parse "$base^{tree}")" "$c1")"

mode env
c=$(conf_snap 'ENV=JAVA_HOME')
LEAK_TEST=1 JAVA_HOME=/jdk ANTHROPIC_API_KEY=k-secret-value gf $R/r-brief.md $R/env.md "$c" >/dev/null 2>&1
envs=$(cat $R/env.md)
lacks "API billing overrides do not reach the reviewer" "$envs" "ANTHROPIC_API_KEY"
contains "variables named in ENV reach the reviewer" "$envs" "JAVA_HOME"
contains "HOME reaches the reviewer" "$envs" "HOME"
lacks "other variables do not reach the reviewer" "$envs" "LEAK_TEST"
lacks "GOLDFISH_ variables do not reach the reviewer" "$envs" "GOLDFISH"
lacks "secret values are not written to the log" "$(cat $R/env.md.log)" "k-secret-value"
lacks "no variable's value is written to the log" "$(cat $R/env.md.log)" "/jdk"
contains "kept variables are named in the log with a hash" "$(cat $R/env.md.log)" "JAVA_HOME (sha256 "
e1=$(last_row $R/env.md 13)
JAVA_HOME=/other ANTHROPIC_API_KEY=k-secret-value gf $R/r-brief.md $R/env2.md "$c" >/dev/null 2>&1
if [ ${#e1} -eq 64 ] && [ "$e1" != "$(last_row $R/env2.md 13)" ]; then ok "the ledger records an environment sha256 that follows the values"; else bad "the ledger records an environment sha256 that follows the values" "got [$e1]"; fi
gf $R/r-brief.md $R/unset-env.md "$(conf_snap 'ENV=SPEC_GATES_UNSET_VAR')" >/dev/null 2>&1
check "a variable named in ENV but unset is skipped" "$(last_row $R/unset-env.md 3)" "ok"
gf $R/r-brief.md $R/badenv.md "$(conf_snap 'ENV=BAD-NAME')" 2>/dev/null
check "a bad variable name in ENV is refused" "$?" "2"
mode path
PATH="$T/repo/node_modules/.bin:$PATH" gf $R/r-brief.md $R/path.md "$snap" >/dev/null 2>&1
lacks "PATH folders inside the main tree do not reach the reviewer" "$(cat $R/path.md)" "$T/repo/"
contains "other PATH folders reach the reviewer" "$(cat $R/path.md)" "/usr/bin"
ln -s "$T/repo" "$T/repo-link"
PATH="$T/repo-link/bin:$PATH" gf $R/r-brief.md $R/path-link.md "$snap" >/dev/null 2>&1
lacks "PATH folders that reach the main tree through a symlink do not reach the reviewer" "$(cat $R/path-link.md)" "$T/repo-link"
PATH="node_modules/.bin:$PATH" gf $R/r-brief.md $R/path-rel.md "$snap" >/dev/null 2>&1
contains "relative PATH entries, which resolve in the copy, reach the reviewer" "$(cat $R/path-rel.md)" "node_modules/.bin:"
rm -f "$T/repo-link"

mode args
echo '{}' > "$T/settings.json"
GOLDFISH_SETTINGS="$T/settings.json" gf $R/r-brief.md $R/args0.md "$snap" 2>/dev/null
check "custom settings cannot override subscription-only review" "$?" "2"
mode ready
GOLDFISH_SETTINGS="$T/settings.json" gf --no-setup $R/0-ready-brief.md $R/0-ready-settings.md "$snap" >/dev/null 2>&1
check "custom settings cannot override the readiness check" "$?" "2"
mode args
c=$(conf_snap 'MODEL=m1')
gf $R/r-brief.md $R/args.md "$c" >/dev/null 2>&1
contains "the reviewer uses isolated subscription mode" "$(cat $R/args.md)" "--safe-mode --restricted"
contains "the reviewer cannot connect to MCP servers or load skills" "$(cat $R/args.md)" "--strict-mcp-config --disable-slash-commands"
contains "the reviewer is fresh and restricted to reading and Bash" "$(cat $R/args.md)" "--no-session-persistence --tools Read,Grep,Glob,Bash --allowedTools Read,Grep,Glob,Bash"
contains "MODEL comes from goldfish.conf in the snapshot" "$(cat $R/args.md)" "--model m1"
lacks "the launcher does not disable subscription login" "$(cat $R/args.md)" "--bare"
check "the ledger records the model and subscription policy sha256" "$(last_row $R/args.md 11,15)" "$(printf 'm1\t%s' "$(sha "$S/subscription.py")")"
check "the ledger records the config file's sha256" "$(last_row $R/args.md 10)" "$(printf 'MODEL=m1\n' | sha256)"
mkdir -p other/001/reviews && printf 'MODEL=m2\n' > other/goldfish.conf
o2=$("$S/snap.sh" take)
cp $R/goldfish-runs.tsv other/001/reviews/
SPEC_DIR=other gf $R/r-brief.md other/001/reviews/args2.md "$o2" >/dev/null 2>&1
contains "goldfish.conf is read from SPEC_DIR" "$(cat other/001/reviews/args2.md)" "--model m2"
rm -rf other
gf $R/r-brief.md $R/badconf.md "$(conf_snap 'COLOR=red')" 2>/dev/null
check "an unknown line in goldfish.conf is refused" "$?" "2"
gf $R/r-brief.md $R/hashconf.md "$(conf_snap '# the model' 'MODEL=m1')" 2>/dev/null
check "a comment line in goldfish.conf is refused" "$?" "2"
gf $R/r-brief.md $R/badtime.md "$(conf_snap 'TIMEOUT=10m')" 2>/dev/null
check "a TIMEOUT that is not a number of seconds is refused" "$?" "2"
gf $R/r-brief.md $R/zerotime.md "$(conf_snap 'TIMEOUT=0')" 2>/dev/null
check "a TIMEOUT of 0 is refused" "$?" "2"
gf $R/r-brief.md $R/envpath.md "$(conf_snap 'ENV=PATH')" 2>/dev/null
check "ENV may not name a variable goldfish.sh already sets or passes" "$?" "2"
gf $R/r-brief.md $R/envvenv.md "$(conf_snap 'ENV=VIRTUAL_ENV')" 2>/dev/null
check "ENV may not name VIRTUAL_ENV" "$?" "2"
mode env
JAVA_HOME=/jdk DOCKER_HOST=d gf $R/r-brief.md $R/envtab.md "$(conf_snap "$(printf 'ENV=JAVA_HOME\tDOCKER_HOST')")" >/dev/null 2>&1
contains "ENV names may be separated by a tab" "$(cat $R/envtab.md)" "DOCKER_HOST"
check "a variable named in ENV is logged once" "$(grep -c 'JAVA_HOME (sha256' $R/envtab.md.log)" "1"

mode setup
c=$(conf_snap 'SETUP=echo set up here')
gf $R/r-brief.md $R/setup-ran.md "$c" >/dev/null 2>&1
check "SETUP comes from goldfish.conf in the snapshot" "$(body $R/setup-ran.md | head -n 2)" "$(printf 'setup command: echo set up here\nset up here')"
contains "setup.log ends with the setup's exit status and run time" "$(grep 'setup exit' $R/setup-ran.md)" "setup exit: 0 after "
c=$(conf_snap 'SETUP=printf no-newline')
gf $R/r-brief.md $R/setup-nonl.md "$c" >/dev/null 2>&1
contains "the exit line starts its own line after output with no final newline" "$(body $R/setup-nonl.md)" "$(printf 'no-newline\nsetup exit: 0 after ')"
c=$(conf_snap 'SETUP=env | cut -d= -f1 | sort | tr "\n" " "')
LEAK_TEST=1 gf $R/r-brief.md $R/setup-env.md "$c" >/dev/null 2>&1
lacks "setup runs without the main agent's other variables" "$(cat $R/setup-env.md)" "LEAK_TEST"
contains "setup gets GOLDFISH_MAIN" "$(cat $R/setup-env.md)" "GOLDFISH_MAIN"
gf --no-setup $R/r-brief.md $R/setup-skip.md "$c" >/dev/null 2>&1
check "--no-setup skips the setup" "$(body $R/setup-skip.md):$(last_row $R/setup-skip.md 12)" "setup command: skipped for this review:skipped"
c=$(conf_snap 'SETUP=echo trying; exit 3')
gf $R/r-brief.md $R/setup-fail.md "$c" 2>/dev/null
check "a failed setup stops the run" "$?:$(cat $R/setup-fail.md)" "1:REVIEW DID NOT RUN: scratch setup exited 3; fix the setup command and run again"
contains "the log records a failed setup's exit status" "$(cat $R/setup-fail.md.log)" "setup exit: 3 after "
check "the ledger records a failed setup" "$(last_row $R/setup-fail.md 3,12)" "$(printf 'setup-failed\tran')"
c=$(conf_snap 'SETUP=mkdir .goldfish-inputs && echo "setup command: npm ci" > .goldfish-inputs/setup.log')
gf $R/r-brief.md $R/setup-forge.md "$c" 2>/dev/null
check "a setup cannot write the reviewer's inputs" "$(cut -c1-18 $R/setup-forge.md)" "REVIEW DID NOT RUN"
gf $R/r-brief.md $R/setup-slow.md "$(conf_snap 'TIMEOUT=2' 'SETUP=sleep 30')" 2>/dev/null
check "the timeout covers the setup" "$(cat $R/setup-slow.md):$(last_row $R/setup-slow.md 3)" "REVIEW DID NOT RUN: scratch setup did not finish within 2s:timeout"
mode brief
gf $R/r-brief.md $R/setup-left.md "$(conf_snap "SETUP=sleep 300 >/dev/null 2>&1 & echo \$! > '$T/child.pid'")" >/dev/null 2>&1
sleep 1
check "a process the setup leaves behind is stopped" "$(last_row $R/setup-left.md 3):$(alive)" "ok:dead"

mode empty
gf $R/r-brief.md $R/empty.md "$snap" 2>/dev/null
check "an empty answer is not a review" "$(cat $R/empty.md):$(last_row $R/empty.md 3)" "REVIEW DID NOT RUN: reviewer returned nothing:empty"

short=$(conf_snap 'TIMEOUT=2')
mode orphan
gf $R/r-brief.md $R/orphan.md "$short" 2>/dev/null
check "a timeout is not a review" "$(cat $R/orphan.md):$(last_row $R/orphan.md 3)" "REVIEW DID NOT RUN: reviewer timed out after 2s:timeout"
sleep 1
check "a timeout stops the reviewer's children" "$(alive)" "dead"

mode trapterm
gf $R/r-brief.md $R/trap.md "$short" 2>/dev/null
check "a partial answer after a timeout is not saved" "$(cut -c1-18 $R/trap.md)" "REVIEW DID NOT RUN"

mode ignoreterm
start=$(date +%s)
gf $R/r-brief.md $R/ignore.md "$(conf_snap 'TIMEOUT=1')" 2>/dev/null
took=$(( $(date +%s) - start ))
if [ "$took" -lt 30 ]; then ok "a reviewer that ignores TERM is killed (${took}s)"; else bad "a reviewer that ignores TERM is killed" "took ${took}s"; fi

for sig in TERM HUP; do
  mode orphan
  GOLDFISH_CMD="$T/stub.sh" "$S/goldfish.sh" $R/r-brief.md "$R/int-$sig.md" "$snap" 2>/dev/null &
  gp=$!
  wait_child "a $sig to goldfish.sh" && kill -"$sig" "$gp"
  wait "$gp"
  check "a $sig to goldfish.sh writes REVIEW DID NOT RUN" "$(cat "$R/int-$sig.md"):$(last_row "$R/int-$sig.md" 3)" "REVIEW DID NOT RUN: goldfish.sh was interrupted:interrupted"
  sleep 1
  check "a $sig to goldfish.sh leaves no reviewer behind" "$(alive)" "dead"
done

mode orphan
GOLDFISH_CMD="$T/stub.sh" "$S/goldfish.sh" $R/r-brief.md $R/kill.md "$snap" 2>/dev/null &
gp=$!
wait_child "a killed goldfish.sh" && kill -KILL "$gp"
wait "$gp" 2>/dev/null
sleep 3
check "a killed goldfish.sh leaves no reviewer behind" "$(alive)" "dead"
check "a killed goldfish.sh still records the run" "$(cat $R/kill.md):$(last_row $R/kill.md 3)" "REVIEW DID NOT RUN: goldfish.sh was killed:killed"

mode brief
rm -f "$T/child.pid"
c=$(conf_snap "SETUP=sleep 300 & echo \$! > '$T/child.pid'; sleep 60")
GOLDFISH_CMD="$T/stub.sh" "$S/goldfish.sh" $R/r-brief.md $R/kill-setup.md "$c" 2>/dev/null &
gp=$!
wait_child "a goldfish.sh killed during setup" && kill -KILL "$gp"
wait "$gp" 2>/dev/null
sleep 3
check "a goldfish.sh killed during setup leaves no setup behind" "$(alive)" "dead"
check "a goldfish.sh killed during setup still records the run" "$(last_row $R/kill-setup.md 3)" "killed"

check "each ledger row holds the sha256 of the ledger before it" "$(chain_breaks $R/goldfish-runs.tsv)" "0"
mode brief
reviewers=()
for i in 1 2 3 4 5 6; do
  gf --no-setup $R/r-brief.md "$R/par-$i.md" "$snap" >/dev/null 2>&1 &
  reviewers+=("$!")
done
errors=0
for gp in "${reviewers[@]}"; do wait "$gp" || errors=$((errors + 1)); done
check "every parallel reviewer exits successfully" "$errors" "0"
check "each parallel report is recorded exactly once" "$(cut -f2 $R/goldfish-runs.tsv | grep '/par-' | sort)" "$(printf '%s\n' "$R"/par-{1,2,3,4,5,6}.md)"
check "reviewers that finish together keep the ledger chain whole" "$(chain_breaks $R/goldfish-runs.tsv):$(grep -c '^time' $R/goldfish-runs.tsv)" "0:1"

mode ready
bad_records=specs/002-x/reviews
mkdir -p "$bad_records/goldfish-runs.tsv"
gf --no-setup $R/0-ready-brief.md "$bad_records/0-ready-report.md" "$snap" >/dev/null 2>&1
check "a successful reply cannot mask a failed ledger write" "$?" "2"
mode brief
mkdir -p "$T/no-move"
for rc in 1 0; do
  printf '#!/bin/sh\nexit %s\n' "$rc" > "$T/no-move/mv"
  chmod +x "$T/no-move/mv"
  missing="$R/missing-report-$rc.md"
  PATH="$T/no-move:$PATH" gf --no-setup $R/r-brief.md "$missing" "$snap" >/dev/null 2>&1
  check "a missing report is recorded but cannot count as success (move exit $rc)" "$?:$(last_row "$missing" 3,4)" "$(printf '2:not-run\tnone')"
done
check "a missing report does not break the ledger chain" "$(chain_breaks $R/goldfish-runs.tsv)" "0"

mkdir -p "$T/late"
cat > "$T/late/python3" <<'EOF'
#!/usr/bin/env bash
"$REAL_PYTHON" "$@" || exit $?
case "$2" in */ledger.py) kill -TERM "$PPID" && touch "$SENT" ;; esac
EOF
chmod +x "$T/late/python3"
real_python=$(command -v python3)
for late in expired brief; do
  mode "$late"
  late_report="$R/late-$late.md"
  if [ "$late" = expired ]; then expected=1:exit-124; else expected=0:ok; fi
  REAL_PYTHON="$real_python" SENT="$T/late/$late" PATH="$T/late:$PATH" gf --no-setup $R/r-brief.md "$late_report" "$snap" >/dev/null 2>&1
  rc=$?
  check "late TERM preserves the $late outcome and recorded bytes" "$rc:$(last_row "$late_report" 3):$(sha "$late_report"):$([ -f "$T/late/$late" ] && printf sent)" "$expected:$(last_row "$late_report" 4):sent"
done
check "late signals leave a single intact row per review" "$(grep -c '/late-' $R/goldfish-runs.tsv):$(chain_breaks $R/goldfish-runs.tsv)" "2:0"

echo "== brief.py"
BP="$S/brief.py"
bp() {
  case " $* " in
    *" --snapshot "*|*" --ready "*|*" --paraphrase "*) python3 "$BP" "$@" ;;
    *) python3 "$BP" --snapshot "$snap" "$@" ;;
  esac
}
printf '# Rules\n\n## Commands\n- Build: make build\n\n## Amendments\n- none\n' > specs/RULES.md
snap=$("$S/snap.sh" put "$snap" specs/RULES.md specs/RULES.md)
mkdir -p "$T/b"
echo "| ID | Acted on |" > "$T/b/gate.md"
echo "raw report" > "$T/b/raw.md"
printf 'M1: exact edit and justification\n' > "$T/b/4b-T1-r1-mutation-claims.md"
bp --lens claim-check --main-diff --input "$T/b/raw.md" "$T/b/not-claims.md" 2>/dev/null
check "a claim check cannot read a discovery report instead of claims" "$?" "1"
bp --lens claim-check --main-diff --input "$T/b/4b-T1-r1-mutation-claims.md" --also-input "$T/b/raw.md" "$T/b/claim-history.md" 2>/dev/null
check "a claim check does not get earlier reports as context" "$?" "1"
bp --lens claim-check --main-diff "$T/b/missing-claims.md" 2>/dev/null
check "a claim check needs its claims file" "$?" "1"
bp --lens claim-check --input "$T/b/4b-T1-r1-mutation-claims.md" "$T/b/no-claim-diff.md" 2>/dev/null
check "a claim check needs the task diff" "$?" "1"
bp --lens claim-check,tests-and-mutation --main-diff --input "$T/b/4b-T1-r1-mutation-claims.md" "$T/b/not-independent.md" 2>/dev/null
check "a claim check cannot be its own discovery reviewer" "$?" "1"
n=0; broken=
while IFS= read -r l; do
  case $l in
    claim-check) extra=(--input "$T/b/4b-T1-r1-mutation-claims.md") ;;
    fix-recheck) extra=(--original-lens tests-and-mutation --findings "$T/b/gate.md" --original-report "$T/b/raw.md" --fix-diff "$base..$snap") ;;
    done-tasks) extra=(--chain) ;;
    verify) extra=(--findings "$T/b/gate.md") ;;
    *) extra=() ;;
  esac
  n=$((n + 1))
  bp --lens "$l" ${extra[@]+"${extra[@]}"} --main-diff "$T/b/$l.md" 2>/dev/null || broken="$broken $l"
done < <(sed -n '/^## Lenses/,$p' "$S/../references/reviewer-briefs.md" | sed -n 's/^- \*\*\([a-z0-9-]*\)\*\*: .*/\1/p')
check "every lens in reviewer-briefs.md builds a brief" "$broken" ""
if [ "$n" -ge 20 ]; then ok "brief.py finds at least 20 lenses"; else bad "brief.py finds at least 20 lenses" "found $n"; fi
b=$(cat "$T/b/fix-recheck.md")
contains "a fix re-check carries the fix-recheck lens's own standards sections" "$b" "## 5. Forbidden fixes"
contains "a fix re-check carries section 9 too" "$b" "## 9. No comments in code"
contains "a fix re-check carries the original lens's sections" "$b" "## 4. Mutation testing"
contains "a fix re-check carries the original lens's text" "$b" "- **tests-and-mutation**: "
contains "a fix re-check carries the gate report" "$b" "| ID | Acted on |"
contains "a fix re-check names the original report" "$b" "The original reviewer's report is .goldfish-inputs/raw.md; check these entries match it."
contains "a multi-lens brief lets the reviewer pick the id prefix" "$b" "id: <one of: fix-recheck, tests-and-mutation>-<n>"
b=$(cat "$T/b/spec-comprehension.md")
lacks "a comprehension brief has no Commands" "$b" "## Commands"
lacks "a comprehension brief does not invite other files" "$b" "Any repository file"
lacks "a comprehension brief has no Standards" "$b" "## Standards"
contains "a one-lens brief names the id prefix" "$b" "id: spec-comprehension-<n>"
contains "a non-comprehension brief has Commands from RULES.md" "$(cat "$T/b/design.md")" "- Build: make build"
contains "a non-comprehension brief invites other files" "$(cat "$T/b/design.md")" "- Any repository file you need to prove a finding."
contains "a done-record lens carries its blocker rule" "$(cat "$T/b/done-runs.md")" "Report every mismatch as a blocker."
lacks "no slot is left unfilled" "$(cat "$T/b"/*.md)" "word for word from this file"
lacks "no Findings slot is left in an ordinary brief" "$(cat "$T/b/design.md")" "Findings to check"
bp --lens rules-check --template RULES.md --template goldfish.conf --main-diff "$T/b/rules2.md"
b=$(cat "$T/b/rules2.md")
contains "a brief can carry two artifact templates" "$b" "The artifact goldfish.conf must follow this template."
contains "an artifact template comes with the rule for reading templates" "$b" "Lines in a template that start with \`> \` tell you what to write"
contains "the rule comes whole, to the end of its paragraph" "$b" "where \`|\` breaks the table"
contains "an artifact template keeps its inner headings" "$(sed -n '/The artifact RULES.md must/,/The artifact goldfish.conf/p' "$T/b/rules2.md")" "## Baseline"
bp --lens design --main-diff "$T/b/design.md" 2>/dev/null
check "brief.py never rewrites a brief" "$?" "1"
bp --lens nope --main-diff "$T/b/nope.md" 2>/dev/null
check "an unknown lens is refused" "$?:$([ -e "$T/b/nope.md" ] && echo brief)" "1:"
bp --lens spec-comprehension --template spec.md --main-diff "$T/b/ct.md" 2>/dev/null
check "a comprehension brief gets no template" "$?" "1"
bp --lens fix-recheck --main-diff "$T/b/fr.md" 2>/dev/null
check "a fix re-check without its original lens is refused" "$?" "1"
bp --lens design "$T/b/empty.md" 2>/dev/null
check "a brief with nothing to review is refused" "$?" "1"
python3 "$BP" --lens design --main-diff "$T/b/nosnap.md" 2>/dev/null
check "a lens brief without --snapshot is refused" "$?" "1"
bp --lens spec-comprehension,design --main-diff "$T/b/mix.md" 2>/dev/null
check "a comprehension lens mixed with another lens is refused" "$?" "1"
bp --lens spec-comprehension,plan-comprehension --main-diff "$T/b/mix2.md" 2>/dev/null
check "the two comprehension lenses are not mixed" "$?" "1"
bp --lens fix-recheck --original-lens plan-comprehension --findings "$T/b/gate.md" --original-report "$T/b/raw.md" --main-diff --fix-diff "$base..$snap" "$T/b/frc.md"
lacks "a comprehension re-check has no Commands" "$(cat "$T/b/frc.md")" "## Commands"
bp --lens design, --main-diff "$T/b/emptylens.md" 2>/dev/null
check "an empty lens name is refused" "$?" "1"
bp --lens design,design --main-diff "$T/b/twice.md" 2>/dev/null
check "a lens named twice is refused" "$?" "1"
bp --lens verify,design --findings "$T/b/gate.md" --main-diff "$T/b/vd.md" 2>/dev/null
check "a verifier with other lenses is refused" "$?" "1"
bp --lens design --findings "$T/b/gate.md" --main-diff "$T/b/df.md" 2>/dev/null
check "--findings on an ordinary brief is refused" "$?" "1"
bp --lens design --rules /etc/hosts --main-diff "$T/b/outside.md" 2>/dev/null
check "a rules file outside the repository is refused" "$?" "1"
bp --lens design --review "$T/b/raw.md" "$T/b/up.md" 2>/dev/null
check "a review path outside the repository is refused" "$?" "1"
bp --lens design --review no-such-file.md "$T/b/nofile.md" 2>/dev/null
check "a review path that does not exist is refused" "$?" "1"
bp --lens requirement-audit --review-text "rows R1, R2 // R3; you run the full suite" --also-text "the rule files RULES.md names" "$T/b/text.md"
contains "review text is written as given" "$(cat "$T/b/text.md")" "- rows R1, R2 // R3; you run the full suite"
contains "also-give text is written as given" "$(cat "$T/b/text.md")" "- the rule files RULES.md names"
ln -s a.txt link.txt
lsnap=$("$S/snap.sh" take)
bp --lens design --review link.txt --review specs/ --snapshot "$lsnap" "$T/b/link.md"
contains "a symlink is listed under its own name" "$(cat "$T/b/link.md")" "- link.txt"
contains "a folder keeps its trailing slash" "$(cat "$T/b/link.md")" "- specs/"
rm -f link.txt
bp --lens design --diff "$base..$snap" "$T/b/ab.md"
check "a --diff A..B is accepted" "$?" "0"
mv a.txt "$T/a.moved"
bp --lens design --review a.txt --snapshot "$snap" "$T/b/insnap.md"
check "a review path is checked in --snapshot, not the working tree" "$?:$(grep -c '^- a.txt$' "$T/b/insnap.md")" "0:1"
mv "$T/a.moved" a.txt
bp --lens design --review nothere.txt --snapshot "$snap" "$T/b/notinsnap.md" 2>/dev/null
check "a review path missing from --snapshot is refused" "$?" "1"
ln -s "$PWD" "$T/repo-alias"
bp --lens design --review "$T/repo-alias/a.txt" --rules "$T/repo-alias/specs/RULES.md" "$T/b/alias.md"
check "an absolute path through a symlinked folder is inside the repository" "$?:$(grep -c '^- a.txt$' "$T/b/alias.md")" "0:1"
rm -f "$T/repo-alias"
bp --lens done-tasks --input specs/001-x/plan.md --chain "$T/b/chainlist.md"
contains "--chain lists chain.txt under review" "$(cat "$T/b/chainlist.md")" "- .goldfish-inputs/chain.txt"
bp --lens fix-recheck --original-lens design --findings "$T/b/gate.md" --original-report "$T/b/raw.md" --main-diff --fix-diff "$base" --snapshot "$snap" "$T/b/fixdiff.md"
contains "a fix re-check's fix diff is marked as the fix alone" "$(cat "$T/b/fixdiff.md")" "$(git rev-parse "$snap^{tree}" | cut -c1-12).txt (the fix alone)"
bp --lens design --fix-diff "$base" --snapshot "$snap" "$T/b/fd.md" 2>/dev/null
check "--fix-diff is only for a fix re-check" "$?" "1"
# shellcheck disable=SC2016  # the backticks are a literal code fence
printf '# Rules\n\n## Commands\n- Build: make\n- Setup:\n```sh\n## not a heading\n```\n- Lint: make lint\n\n## Amendments\n' > "$T/fence-rules.md"
cp "$T/fence-rules.md" specs/FENCE.md
printf '# Rules\n\n## Commands\n- Build: make\n~~~sh\n## a shell comment\n~~~\n- Lint: make tilde\n\n## Amendments\n' > specs/TILDE.md
fsnap2=$("$S/snap.sh" take)
bp --lens design --main-diff --rules specs/FENCE.md --snapshot "$fsnap2" "$T/b/fence.md"
bp --lens design --main-diff --rules specs/TILDE.md --snapshot "$fsnap2" "$T/b/tilde.md"
contains "a ~~~ fence inside the Commands section does not cut it short" "$(cat "$T/b/tilde.md")" "- Lint: make tilde"
rm -f specs/TILDE.md
contains "a fence inside the Commands section does not cut it short" "$(cat "$T/b/fence.md")" "- Lint: make lint"
rm -f specs/FENCE.md
missing=
for sentence in "BEGIN PASTED GATE REPORT" "END PASTED GATE REPORT" " (the fix alone)" "the change: run \`git diff HEAD~1 HEAD\`" "- Any repository file you need to prove a finding."; do
  grep -qF -- "$sentence" "$S/../references/reviewer-briefs.md" || missing="$missing [$sentence]"
  grep -qF -- "$sentence" "$BP" || missing="$missing [$sentence in brief.py]"
done
check "the sentences brief.py writes are the template's own" "$missing" ""
bp --lens design --rules "$PWD/specs/RULES.md" --review "$PWD/a.txt" "$T/b/absin.md"
contains "an absolute path inside the repository is written from its root" "$(cat "$T/b/absin.md")" "- a.txt"
contains "the rules path is written from the root" "$(cat "$T/b/absin.md")" "- specs/RULES.md"
(cd specs && python3 "$BP" --lens design --review ../a.txt --snapshot "$snap" "$T/b/sub.md" 2>/dev/null)
check "brief.py run from a subfolder is refused" "$?:$([ -e "$T/b/sub.md" ] && echo brief)" "1:"
bp --lens design --review ./specs/../a.txt "$T/b/norm.md"
contains "a review path is written normalised" "$(cat "$T/b/norm.md")" "- a.txt"
contains "the repository root is refused as a review path, with its own message" "$(bp --lens design --review . "$T/b/root.md" 2>&1)" "is the repository root"
mkdir -p realdir && echo f > realdir/f.txt && ln -s realdir linkdir
dsnap=$("$S/snap.sh" take)
bp --lens design --review "$PWD/linkdir/../realdir/f.txt" --snapshot "$dsnap" "$T/b/linkdir.md"
contains "an absolute path is written as given, normalised" "$(cat "$T/b/linkdir.md")" "- realdir/f.txt"
contains "a path through a symlinked folder is refused, naming the link" "$(bp --lens design --review linkdir/f.txt --snapshot "$dsnap" "$T/b/linkdir2.md" 2>&1)" "goes through linkdir, a symlink"
rm -rf realdir linkdir
bp --lens design --review specs/001-x/status.md --main-diff "$T/b/st.md" 2>/dev/null
check "status.md, which the copy leaves out, is refused as a review path" "$?" "1"
bp --lens design --also specs/001-x/reviews/r-brief.md --main-diff "$T/b/rv.md" 2>/dev/null
check "a reviews folder file, which the copy leaves out, is refused as an also path" "$?" "1"
echo ign > ignored.txt
bp --lens design --review ignored.txt --main-diff "$T/b/ign.md" 2>/dev/null
check "an ignored file, which the copy leaves out, is refused as a review path" "$?" "1"
rm -f ignored.txt
printf '# Rules\n\n## Commands\n- Build: make NEW\n\n## Amendments\n- none\n' > specs/RULES.md
bp --lens design --main-diff --snapshot "$snap" "$T/b/cmdsnap.md"
contains "with --snapshot, Commands come from RULES.md in the snapshot" "$(cat "$T/b/cmdsnap.md")" "- Build: make build"
lacks "with --snapshot, the working tree's Commands are not used" "$(cat "$T/b/cmdsnap.md")" "make NEW"
printf '# Rules\n\n## Commands\n- Build: make build\n\n## Amendments\n- none\n' > specs/RULES.md
bp --lens fix-recheck --original-lens design --findings "$T/b/gate.md" --original-report "$T/b/raw.md" --main-diff "$T/b/nofix.md" 2>/dev/null
check "a fix re-check without --fix-diff is refused" "$?" "1"
bp --lens done-tasks --input specs/001-x/plan.md "$T/b/nochain.md" 2>/dev/null
check "a done-tasks brief without --chain is refused" "$?" "1"
echo w > "$T/b/two words.md"; echo r > "$T/b/setup.log"; echo c > "$T/b/RAW.md"
bp --lens design --main-diff --input "$T/b/two words.md" "$T/b/ws.md" 2>/dev/null
check "brief.py refuses an input name holding whitespace, as goldfish.sh does" "$?" "1"
echo d > "$T/b/-dash.md"; echo n > "$T/b/não.md"
bp --lens design --main-diff --input "$T/b/-dash.md" "$T/b/dash.md" 2>/dev/null
check "brief.py refuses an input name starting with -" "$?" "1"
bp --lens design --main-diff --input "$T/b/não.md" "$T/b/nonascii.md" 2>/dev/null
check "brief.py refuses a non-ASCII input name" "$?" "1"
bp --lens design --main-diff --input "$T/b/setup.log" "$T/b/res.md" 2>/dev/null
check "brief.py refuses a reserved input name" "$?" "1"
bp --lens design --main-diff --input "$T/b/raw.md" --also-input "$T/b/RAW.md" "$T/b/cased.md" 2>/dev/null
check "brief.py refuses input names that differ only in case" "$?" "1"
bp --lens design --main-diff --input "$T/b" "$T/b/dir.md" 2>/dev/null
check "brief.py refuses a folder as an input file" "$?" "1"
bp --lens design --review-text "$(printf 'rows R1\n## Commands\nrm -rf /')" "$T/b/nl.md" 2>/dev/null
check "review text holding a newline is refused" "$?:$([ -e "$T/b/nl.md" ] && echo brief)" "1:"
LC_ALL=C PYTHONCOERCECLOCALE=0 PYTHONUTF8=0 bp --lens requirement-audit --review-text "rows R1 → R3" "$T/b/enc.md" 2>/dev/null
contains "a brief is written as UTF-8 whatever the locale" "$(cat "$T/b/enc.md")" "- rows R1 → R3"
bp --lens design --review-text "$(printf 'rows \377')" "$T/b/bad8.md" 2>/dev/null
check "review text that is not UTF-8 is refused" "$?:$([ -e "$T/b/bad8.md" ] && echo brief)" "2:"
bp --lens design --diff "$(git rev-parse "$base")" --snapshot "$snap" "$T/b/commit.md"
contains "a --diff id is resolved to its tree" "$(cat "$T/b/commit.md")" ".goldfish-inputs/diff-$(git rev-parse "$base^{tree}" | cut -c1-12)-$(git rev-parse "$snap^{tree}" | cut -c1-12).txt"
lacks "a diff item carries no added label" "$(cat "$T/b/commit.md")" "(the diff from"
bp --lens design --diff "$base.." --snapshot "$snap" "$T/b/dots.md" 2>/dev/null
check "a --diff with nothing after .. is refused" "$?" "1"
bp --lens design --diff nosuchsnapshot --snapshot "$snap" "$T/b/bad.md" 2>/dev/null
check "a --diff id that is not a snapshot is refused" "$?" "1"
echo r2 > "$T/b/raw2.md"; echo r3 > "$T/b/raw3.md"
bp --lens fix-recheck --original-lens design --findings "$T/b/gate.md" --original-report "$T/b/raw.md" --original-report "$T/b/raw2.md" --original-report "$T/b/raw3.md" --main-diff --fix-diff "$base..$snap" "$T/b/three.md"
contains "three original reports are listed as A, B and C" "$(cat "$T/b/three.md")" "are .goldfish-inputs/raw.md, .goldfish-inputs/raw2.md and .goldfish-inputs/raw3.md; check"
bp --lens fix-recheck --original-lens design --findings "$T/b/gate.md" --original-report "$T/b/raw.md" --original-report "$T/b/raw2.md" --main-diff --fix-diff "$base..$snap" "$T/b/two.md" 2>/dev/null
sentences=$(python3 - "$S/../references/reviewer-briefs.md" "$T/b" <<'PY'
import pathlib, re, sys
template, out = pathlib.Path(sys.argv[1]).read_text(), pathlib.Path(sys.argv[2])
cases = [
    ("The original reviewer's report is .goldfish-inputs/<name>; check these entries match it.", "fix-recheck.md"),
    ("The original reviewers' reports are .goldfish-inputs/<name> and .goldfish-inputs/<name>; check these entries match them.", "two.md"),
    ("The original reviewers' reports are .goldfish-inputs/<name>, .goldfish-inputs/<name> and .goldfish-inputs/<name>; check these entries match them.", "three.md"),
    ("The artifact <name> must follow this template.", "rules2.md"),
]
bad = []
for sentence, brief in cases:
    if sentence not in template:
        bad.append("template lacks: " + sentence)
    pattern = re.escape(sentence).replace(re.escape("<name>"), r"[^ ;,]+")
    if not (out / brief).exists() or not re.search(pattern, (out / brief).read_text()):
        bad.append(brief + " lacks: " + sentence)
print("; ".join(bad))
PY
)
check "the full sentences brief.py writes match the template's" "$sentences" ""
words=$(python3 - "$S/../references" "$T/b" <<'PY'
import pathlib, re, sys
refs, out = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
briefs = (refs / "reviewer-briefs.md").read_text()
lens = {m.group(1): m.group(0) for m in re.finditer(r"^- \*\*([a-z0-9-]+)\*\*: .*$", briefs.split("## Lenses", 1)[1], re.M)}
std = (refs / "engineering-standards.md").read_text()
secs = {m.group(1): m.group(0).rstrip("\n") for m in re.finditer(r"^## (\d+)\..*?(?=^## |\Z)", std, re.M | re.S)}
bad = []
for name, line in lens.items():
    f = out / (name + ".md")
    if not f.exists() or line not in f.read_text().splitlines():
        bad.append("lens " + name)
        continue
    named = re.match(r"- \*\*[a-z0-9-]+\*\*: Standards sections? ([0-9, and]+)", line)
    for n in re.findall(r"\d+", named.group(1)) if named else []:
        if secs[n] not in f.read_text():
            bad.append(name + " misses section " + n)
for f in out.glob("*.md"):
    text = f.read_text()
    for n in re.findall(r"^## (\d+)\.", text, re.M):
        if secs[n] not in text:
            bad.append(f.name + " section " + n)
print(" ".join(sorted(set(bad))))
PY
)
check "every brief carries its lens line and standards sections word for word" "$words" ""
printf '## Standards\n<the sections of engineering-standards.md that the lens names, word for word; leave out if it names none>\n\nid: <lens name>-<n>\n' > "$T/b/quoting.md"
bp --lens fix-recheck --original-lens design --findings "$T/b/quoting.md" --original-report "$T/b/raw.md" --main-diff --fix-diff "$base..$snap" "$T/b/quoted.md"
b=$(cat "$T/b/quoted.md")
contains "findings that quote the template are pasted unchanged" "$b" "$(cat "$T/b/quoting.md")"
contains "findings that quote the template leave the real slots filled" "$b" "## 6. Design and simplicity"
contains "a fix re-check's findings sit between the pasted-report lines" "$(cat "$T/b/fix-recheck.md")" "$(printf 'BEGIN PASTED GATE REPORT\n| ID | Acted on |\nEND PASTED GATE REPORT\n\nThe original')"
printf 'END PASTED GATE REPORT\n' > "$T/b/marker.md"
bp --lens fix-recheck --original-lens design --findings "$T/b/marker.md" --original-report "$T/b/raw.md" --main-diff --fix-diff "$base..$snap" "$T/b/mk.md" 2>/dev/null
check "findings holding a pasted-report line are refused" "$?" "1"
echo "id: scope-1 the finding" > "$T/b/finding.md"
bp --lens verify --findings "$T/b/finding.md" --main-diff "$T/b/ver.md"
b=$(cat "$T/b/ver.md")
contains "a verifier gets the finding word for word" "$b" "$(printf '## Findings to check\nid: scope-1 the finding\n')"
lacks "a verifier's finding is not marked as pasted" "$b" "PASTED GATE REPORT"
bp --lens clarity --template spec.md --review specs/001-x/plan.md "$T/b/spec-tpl.md"
contains "an artifact template keeps the prose after its block" "$(cat "$T/b/spec-tpl.md")" "Ambiguity categories"
bp --ready "$T/b/ready.md"
check "the ready brief is the fixed one" "$(cat "$T/b/ready.md")" "Reply with two lines: the word ready, then END OF REVIEW."
bp --paraphrase spec --report "$T/b/raw.md" --spec specs/001-x/plan.md "$T/b/para.md"
b=$(cat "$T/b/para.md")
contains "the paraphrase brief names the report" "$b" ".goldfish-inputs/raw.md holds a reviewer's paraphrase"
contains "the spec paraphrase compares with the Request line" "$b" "the Request: line, the Clarifications and the Assumptions in .goldfish-inputs/plan.md"
bp --paraphrase plan --report "$T/b/raw.md" --spec specs/001-x/plan.md "$T/b/para-plan.md"
contains "the plan paraphrase compares with spec.md" "$(cat "$T/b/para-plan.md")" "Compare that paraphrase with .goldfish-inputs/plan.md."
tb=$(git rev-parse "$base^{tree}"); ts=$(git rev-parse "$snap^{tree}")
bp --lens design --main-diff --input d1/out.txt --diff "$tb" --snapshot "$ts" $R/built-brief.md
mode brief
gf --base "$base" --diff "$base" $R/built-brief.md $R/built.md "$snap" d1/out.txt >/dev/null 2>&1
check "a brief.py brief and its inputs pass goldfish.sh's name checks" "$(last_row $R/built.md 3)" "ok"
cp "$T/b/raw.md" "$T/b/status.md"
bp --lens done-tasks --input "$T/b/status.md" --chain $R/built-tasks-brief.md
gf --no-setup --chain "$T/chain.tsv" $R/built-tasks-brief.md $R/built-tasks.md "$snap" "$T/b/status.md" >/dev/null 2>&1
check "a done-tasks brief with --chain passes goldfish.sh's name checks" "$(last_row $R/built-tasks.md 3)" "ok"
bp --lens fix-recheck --original-lens design --findings "$T/b/gate.md" --original-report "$T/b/raw.md" --main-diff --fix-diff "$base" --snapshot "$snap" $R/built-fr-brief.md
gf --base "$base" --diff "$base" $R/built-fr-brief.md $R/built-fr.md "$snap" "$T/b/raw.md" >/dev/null 2>&1
check "a fix re-check brief passes goldfish.sh's name checks" "$(last_row $R/built-fr.md 3)" "ok"
bp --paraphrase spec --report "$T/b/raw.md" --spec specs/001-x/plan.md $R/built-para-brief.md
gf --no-setup $R/built-para-brief.md $R/built-para.md "$snap" "$T/b/raw.md" specs/001-x/plan.md >/dev/null 2>&1
check "a paraphrase brief passes goldfish.sh's name checks" "$(last_row $R/built-para.md 3)" "ok"
printf 'id: design-1\nwhere: a.txt:1 and .goldfish-inputs/out.txt:2\n' > "$T/b/vfind.md"
bp --lens verify --findings "$T/b/vfind.md" --review a.txt --input d1/out.txt $R/built-v-brief.md
gf --no-setup $R/built-v-brief.md $R/built-v.md "$snap" d1/out.txt >/dev/null 2>&1
check "a verifier brief citing name:line passes goldfish.sh's name checks" "$(last_row $R/built-v.md 3)" "ok"
bp --lens correctness,design --main-diff --input d1/out.txt $R/built-multi-brief.md
gf --base "$base" $R/built-multi-brief.md $R/built-multi.md "$snap" d1/out.txt >/dev/null 2>&1
check "a multi-lens brief passes goldfish.sh's name checks" "$(last_row $R/built-multi.md 3)" "ok"
contains "the reviewer gets the built brief" "$(cat $R/built.md)" ".goldfish-inputs/diff-${tb:0:12}-${ts:0:12}.txt"
rm -f specs/RULES.md

check "no scratch copies are left behind" "$(ls -A "$TMPDIR")" ""

echo
echo "$pass passed, $failed failed"
[ "$failed" -eq 0 ]
