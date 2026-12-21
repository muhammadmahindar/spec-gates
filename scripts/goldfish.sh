#!/usr/bin/env bash
# Run one review in a disposable copy for the native session driver or a headless benchmark.
#
#   goldfish.sh [--base <snapshot>] [--diff <A>[..<B>]]... [--chain <file>] [--no-setup]
#               <brief> <report> <snapshot> [<input file>...]
#
# - Refuses to run if <report> or <report>.log already exists (a retry gets a new report name),
#   if <report> is not in a <SPEC_DIR>/<change>/reviews/ folder of this repository, if the
#   snapshot has no <SPEC_DIR> folder, or, for any report not named 0-ready*, if the ledger has no
#   passing 0-ready* run with the same reviewer command and review policy.
# - Copies the brief and input files before hashing them, and checks them again before the
#   reviewer starts and after it ends, so the record matches what the reviewer read.
# - Builds a scratch copy that is its own git repository. With --base it holds two commits, the
#   base then <snapshot>, so `git diff HEAD~1 HEAD` and "affected tests" tools work; otherwise one
#   commit of <snapshot>. Neither holds review files, status.md or done.md.
# - Reads SETUP, ENV, MODEL and TIMEOUT from <SPEC_DIR>/goldfish.conf as it is in <snapshot>
#   (KEY=value lines; blank lines are skipped, anything else is refused), so they are reviewed
#   with the rules and cannot be chosen per call. Without the file: no setup, no extra variables, default model, 3600 seconds.
# - Runs SETUP in the copy, unless --no-setup, in the same clean environment as the reviewer plus
#   $GOLDFISH_MAIN (the main working tree). TIMEOUT covers setup and review together.
# - Refuses a brief that names a .goldfish-inputs/ file this run does not provide, or that does
#   not name every file this run provides there (setup.log aside), so the brief and the inputs
#   cannot drift apart. Input file names use only letters, digits and _ + . - (starting with a
#   letter or digit), so a name after .goldfish-inputs/ is the longest run of those characters,
#   without trailing dots: `name:42`, `name|` and `name...` all name `name`. A run followed by a
#   glob character (* ? [ {) is a pattern, not a name, and is not checked. Names between the lines BEGIN PASTED GATE REPORT and END PASTED GATE
#   REPORT, pasted from earlier reports, may cite files of earlier runs. Refuses a brief that asks
#   for the main diff when no --base is given.
# - After setup, fills .goldfish-inputs/: the input files under their file names, each --diff as
#   diff-<A>-<B>.txt (tree ids cut to 12 characters; B defaults to <snapshot>), the --chain file's
#   snapshots with the paths changed between each and the next as chain.txt, and the setup output
#   as setup.log, ending with the setup's exit status and run time. Every diff and path list
#   there comes from recorded snapshots.
# - The session driver hands a fixed brief to a fresh native reviewer. The alternate
#   headless evaluator checks the saved subscription login. Neither switches providers.
# - Keeps the reviewer's final answer, unedited, as <report> only if its last line is
#   END OF REVIEW and something comes before it, so an answer cut short is not taken for a
#   review. Logs go to <report>.log, and one line per run goes to goldfish-runs.tsv next to the
#   report, under a lock, with the result and the sha256 of the report, brief, inputs (the log's
#   "== input", "== diff" and "== chain" lines), config, environment, reviewer command, settings
#   file and the ledger before the line was added. The log names each kept variable with the
#   sha256 of its value, never the value.
# - On any failure, timeout or interruption writes a line starting "REVIEW DID NOT RUN" to
#   <report> and exits 1. The running process group is stopped when it ends, and also if
#   goldfish.sh itself is killed.
#
# Environment for headless benchmarks only: GOLDFISH_CMD and CLAUDE_CONFIG_DIR.
# GOLDFISH_KEEP=1 to keep the copy, SPEC_DIR (default: specs).
set -uo pipefail
set -m
unset CDPATH

usage() { awk 'NR == 1 { next } /^#/ { print; next } { exit }' "$0" >&2; exit 2; }
die() { echo "goldfish: $1" >&2; exit 2; }
abs() { (cd -- "$(dirname -- "$1")" 2>/dev/null && printf '%s/%s\n' "$(pwd -P)" "$(basename -- "$1")"); }
sha256() { if command -v sha256sum >/dev/null; then sha256sum; else shasum -a 256; fi | cut -d' ' -f1; }
sha() { sha256 < "$1"; }
passed_var() {
  case "$1" in
    PATH|TMPDIR|GOLDFISH_MAIN|HOME|USER|LOGNAME|SHELL|TERM|LANG|LC_*|TZ|CLAUDE_CONFIG_DIR) return 0 ;;
  esac
  return 1
}

base=
diffs=()
chain=
no_setup=0
while [ $# -gt 0 ]; do
  case "$1" in
    --base) [ $# -ge 2 ] || usage; base=$2; shift 2 ;;
    --diff) [ $# -ge 2 ] || usage; diffs+=("$2"); shift 2 ;;
    --chain) [ $# -ge 2 ] || usage; chain=$2; shift 2 ;;
    --no-setup) no_setup=1; shift ;;
    --*) usage ;;
    *) break ;;
  esac
done
[ $# -ge 3 ] || usage
arg_brief=$1; arg_report=$2; snap=$3; shift 3
brief_src=$(abs "$arg_brief"); report=$(abs "$arg_report")
[ -n "$brief_src" ] && [ -f "$brief_src" ] || die "no brief at $arg_brief"
[ -n "$report" ] || die "the folder for report $arg_report does not exist"
[ ! -e "$report" ] || die "$arg_report already exists; give a retry its own report name"
[ ! -e "$report.log" ] || die "$arg_report.log already exists; give a retry its own report name"
here=$(cd "$(dirname "$0")" && pwd)
main=$(git rev-parse --show-toplevel) || exit 2
spec_dir=${SPEC_DIR:-specs}
while [ "${spec_dir%/}" != "$spec_dir" ]; do spec_dir=${spec_dir%/}; done
reviews=$(dirname "$report")
[ "$(basename "$reviews")" = reviews ] && [ "$(dirname "$(dirname "$reviews")")" = "$main/$spec_dir" ] \
  || die "a report goes in a $spec_dir/<change>/reviews/ folder of this repository: $arg_report"

tree_of() { git -C "$main" rev-parse --verify -q "$1^{tree}" || die "$1 is not a snapshot in this repository"; }
snap_tree=$(tree_of "$snap") || exit 2
git -C "$main" cat-file -e "$snap_tree:$spec_dir" 2>/dev/null || die "snapshot $snap has no $spec_dir folder; set SPEC_DIR to the specs folder"
base_tree=
[ -z "$base" ] || { base_tree=$(tree_of "$base") || exit 2; }
diff_pairs=()
for d in ${diffs[@]+"${diffs[@]}"}; do
  case "$d" in
    *..*) a=$(tree_of "${d%%..*}") || exit 2; b=$(tree_of "${d#*..}") || exit 2 ;;
    *) a=$(tree_of "$d") || exit 2; b=$snap_tree ;;
  esac
  diff_pairs+=("$a $b")
done
chain_lines=()
if [ -n "$chain" ]; then
  [ -f "$chain" ] || die "no chain file $chain"
  while IFS=$'\t' read -r label id || [ -n "$label" ]; do
    [ -n "$label" ] || continue
    [ -n "${id:-}" ] || die "chain line needs a label, a tab and a snapshot: $label"
    t=$(tree_of "$id") || exit 2
    chain_lines+=("$t $label")
  done < "$chain"
fi

conf=$(git -C "$main" cat-file -p "$snap_tree:$spec_dir/goldfish.conf" 2>/dev/null || true)
setup=; extra_env=; model=; timeout=3600
while IFS= read -r line || [ -n "$line" ]; do
  case "$line" in
    '') ;;
    SETUP=*) setup=${line#SETUP=} ;;
    ENV=*) extra_env=$(printf '%s' "${line#ENV=}" | tr '\t' ' ') ;;
    MODEL=*) model=${line#MODEL=} ;;
    TIMEOUT=*) timeout=${line#TIMEOUT=} ;;
    *) die "unknown line in $spec_dir/goldfish.conf: $line" ;;
  esac
done <<< "$conf"
case "$timeout" in ''|*[!0-9]*|0) die "TIMEOUT in $spec_dir/goldfish.conf must be a number of seconds above 0" ;; esac
for n in $extra_env; do
  [[ $n =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]] || die "ENV in $spec_dir/goldfish.conf holds a bad variable name: $n"
  ! passed_var "$n" || die "ENV in $spec_dir/goldfish.conf names $n, which goldfish.sh already sets or passes"
  case "$n" in
    ANTHROPIC_*|CLAUDE_*|CLAUDECODE*|AWS_*|AZURE_*|GOOGLE_*|VERTEX_*|CLOUD_ML_*|GOLDFISH_*|*PROXY|*proxy|SSL_CERT_FILE|NODE_EXTRA_CA_CERTS|NODE_OPTIONS|BASH_ENV|ENV|LD_*|DYLD_*) die "ENV may not override the review launcher" ;;
  esac
  [ "$n" != VIRTUAL_ENV ] || die "ENV in $spec_dir/goldfish.conf names VIRTUAL_ENV, which points into the main tree"
done
if [ -n "$conf" ]; then conf_sha=$(git -C "$main" cat-file -p "$snap_tree:$spec_dir/goldfish.conf" | sha256); else conf_sha=none; fi

native=${SPEC_GATES_NATIVE_QUEUE:-}
if [ -n "$native" ]; then
  [ -d "$native" ] && [ ! -e "$native/abort" ] || die "native session is closed"
  [ -z "$model" ] || die "native model selection belongs to the host; leave MODEL empty"
  cmd_path="$here/goldfish.sh"
  settings="$here/session.py"
  args=(request "$native")
else
  [ -n "${GOLDFISH_CMD:-}" ] || die "use the session driver; no automatic headless fallback"
  cmd=$GOLDFISH_CMD
  case "$cmd" in */*) cmd=$(abs "$cmd") ;; esac
  cmd_path=$(command -v "$cmd") || die "reviewer command $cmd not found"
  [ -z "${GOLDFISH_SETTINGS:-}" ] || die "GOLDFISH_SETTINGS cannot override the subscription policy"
  settings="$here/subscription.py"
  args=(review --cli "$cmd_path")
  [ -z "$model" ] || args+=(--model "$model")
fi
cmd_sha=$(sha "$cmd_path") || die "missing reviewer command"
settings_sha=$(sha "$settings") || die "missing review policy"
review_python=$(python3 -I -c 'import sys; print(sys.executable)') || die "Python 3 is required for the review launcher"
[ -x "$review_python" ] || die "cannot resolve the review interpreter"
ledger="$reviews/goldfish-runs.tsv"
ready=0
case "${report##*/}" in
  0-ready*)
    ready=1
    [ "$no_setup" = 1 ] && [ -z "$base$chain" ] && [ "${#diffs[@]}" = 0 ] && [ "$#" = 0 ] ||
      die "a ready run needs --no-setup with no base, diffs, chain or input files"
    ;;
  *) awk -F'\t' -v c="$cmd_sha" -v s="$settings_sha" 'NR > 1 && $2 ~ /(^|\/)0-ready[^\/]*$/ && $3 == "ok" && $14 == c && $15 == s { f = 1 } END { exit !f }' "$ledger" 2>/dev/null \
       || die "no passing 0-ready run in $ledger used this reviewer command and review policy; run a new ready run first" ;;
esac

input_srcs=()
input_names=()
for f in "$@"; do
  [ -f "$f" ] || die "no input file $f"
  n=$(basename -- "$f")
  LC_ALL=C grep -qE '^[A-Za-z0-9][A-Za-z0-9_+.-]*$' <<<"$n" ||
    die "input file names use only letters, digits and _ + . - and start with a letter or digit: rename \"$n\""
  input_names+=("$n")
  input_srcs+=("$(abs "$f")")
done
reserved=$(printf '%s\n' ${input_names[@]+"${input_names[@]}"} | LC_ALL=C awk '{ n = tolower($0) } n == "setup.log" || n == "chain.txt" || n ~ /^diff-.*\.txt$/ { print; exit }')
[ -z "$reserved" ] || die "input names setup.log, chain.txt and diff-*.txt are reserved: $reserved"
twice=$(printf '%s\n' ${input_names[@]+"${input_names[@]}"} | LC_ALL=C awk '{ n = tolower($0) } seen[n]++ { print; exit }')
[ -z "$twice" ] || die "two input files are named $twice, ignoring case; rename one"
provided=$(
  printf '%s\n' setup.log ${input_names[@]+"${input_names[@]}"}
  [ -z "$chain" ] || echo chain.txt
  for p in ${diff_pairs[@]+"${diff_pairs[@]}"}; do a=${p% *}; b=${p#* }; echo "diff-${a:0:12}-${b:0:12}.txt"; done
)
refs=$(PROVIDED=$provided LC_ALL=C awk '
  BEGIN { n = split(ENVIRON["PROVIDED"], a, "\n"); for (i = 1; i <= n; i++) given[a[i]] = 1 }
  $0 == "BEGIN PASTED GATE REPORT" { pasted = 1 }
  $0 == "END PASTED GATE REPORT" { pasted = 0 }
  {
    line = $0
    while ((k = index(line, ".goldfish-inputs/")) > 0) {
      before = substr(line, k - 1, 1); rest = substr(line, k + 17)
      match(rest, /^[A-Za-z0-9_+.-]*/); ref = substr(rest, 1, RLENGTH); next_c = substr(rest, RLENGTH + 1, 1)
      line = substr(rest, RLENGTH + 1)
      sub(/\.+$/, "", ref)
      if (before ~ /[*_]/ && ref ~ /_$/) sub(/_+$/, "", ref)
      if (ref == "" || pasted) continue
      if (ref in given) print "named " ref
      else if (next_c !~ /[*?[{]/ || before == next_c) print "unprovided .goldfish-inputs/" ref
    }
  }' "$brief_src")
unprovided=$(printf '%s\n' "$refs" | sed -n 's/^unprovided //p' | head -n 1)
[ -z "$unprovided" ] || die "the brief names $unprovided, which this run does not provide"
# shellcheck disable=SC2016  # the backticks are literal text in the brief
[ -n "$base" ] || ! grep -qxF -- '- the change: run `git diff HEAD~1 HEAD`' "$brief_src" ||
  die "the brief asks for the main diff, but no --base was given"
while IFS= read -r n; do
  [ "$n" = setup.log ] || grep -qxF -- "named $n" <<<"$refs" ||
    die "the brief does not name .goldfish-inputs/$n, which this run provides"
done <<<"$provided"

keep=()
clean_path=
IFS=: read -r -a path_parts <<< "$PATH"
for d in ${path_parts[@]+"${path_parts[@]}"}; do
  case "$d" in /*) real=$d ;; *) clean_path=${clean_path:+$clean_path:}$d; continue ;; esac
  rest=
  while [ -n "$real" ] && [ ! -d "$real" ]; do rest=/${real##*/}$rest; real=${real%/*}; done
  real=$(cd "${real:-/}" 2>/dev/null && pwd -P)$rest || real=$d
  case "$real" in "$main"|"$main"/*) ;; *) clean_path=${clean_path:+$clean_path:}$d ;; esac
done
for k in $(compgen -e); do
  case " $extra_env " in *" $k "*) continue ;; esac
  if [ "$k" = PATH ]; then keep+=("PATH=$clean_path"); elif [ "$k" != TMPDIR ] && [ "$k" != GOLDFISH_MAIN ] && passed_var "$k"; then keep+=("$k=${!k}"); fi
done
for k in $extra_env; do
  [ -z "${!k+x}" ] || keep+=("$k=${!k}")
done
env_sha=$(printf '%s\n' ${keep[@]+"${keep[@]}"} | LC_ALL=C sort -u | sha256)

work=$(mktemp -d "${TMPDIR:-/tmp}/goldfish.XXXXXX")
chmod 700 "$work"
mkdir -p "$work/in" "$work/tmp"
cp "$brief_src" "$work/brief.md"
brief="$work/brief.md"
if [ "$ready" = 1 ]; then
  if ! python3 "$here/brief.py" --ready "$work/expected.md" || ! cmp -s "$work/expected.md" "$brief"; then
    rm -rf "$work"
    die "use brief.py --ready for the ready run"
  fi
fi
inputs=()
for f in ${input_srcs[@]+"${input_srcs[@]}"}; do cp "$f" "$work/in/"; inputs+=("$work/in/$(basename "$f")"); done
if [ "$(find "$work/in" -mindepth 1 -maxdepth 1 | wc -l | tr -d ' ')" != "${#inputs[@]}" ]; then
  rm -rf "$work"
  die "two input files have the same name on this file system; rename one"
fi
log="$report.log"
brief_sha=$(sha "$brief")
seal() { for f in "$brief" ${inputs[@]+"${inputs[@]}"}; do sha "$f"; done | sha256; }
sealed=$(seal)
pid=
watch=
result=
parent=$$
setup_state=none
if [ "$no_setup" = 1 ]; then setup_state=skipped; elif [ -n "$setup" ]; then setup_state=ran; fi
: > "$log"
{
  echo "== brief: $brief_src (sha256 $brief_sha)"
  echo "== snapshot: $snap (tree $snap_tree)"
  echo "== base: ${base:-none}${base_tree:+ (tree $base_tree)}"
  echo "== specs folder: $spec_dir"
  echo "== config: $spec_dir/goldfish.conf in the snapshot (sha256 $conf_sha)"
  echo "== setup ($setup_state): ${setup:-none}"
  echo "== command: $cmd_path (sha256 $cmd_sha) ${args[*]}"
  echo "== settings: ${settings:-none} (sha256 $settings_sha)"
  echo "== environment (sha256 $env_sha):"
  for kv in ${keep[@]+"${keep[@]}"}; do
    echo "   ${kv%%=*} (sha256 $(printf '%s' "${kv#*=}" | sha256))"
  done
  for ((i = 0; i < ${#inputs[@]}; i++)); do echo "== input: ${input_srcs[$i]} (sha256 $(sha "${inputs[$i]}"))"; done
  for p in ${diff_pairs[@]+"${diff_pairs[@]}"}; do echo "== diff: ${p% *} -> ${p#* }"; done
  [ -z "$chain" ] || echo "== chain: $chain (${#chain_lines[@]} snapshots)"
} >>"$log"
inputs_sha=$(grep -E '^== (input|diff|chain):' "$log" | sha256)

record_and_exit() {
  local outcome=$1 status=$2 rsha=none
  if [ -f "$report" ]; then
    rsha=$(sha "$report") || { rsha=none; status=2; }
  fi
  if [ "$outcome" = ok ] && [ "$rsha" = none ]; then
    echo "goldfish: no verifiable report at $arg_report" >&2
    outcome=not-run
    status=2
  fi
  python3 -I "$here/ledger.py" "$ledger" "${report#"$main"/}" "$outcome" "$rsha" "$brief_sha" "$inputs_sha" \
    "$snap_tree" "${base_tree:-none}" "$spec_dir" "$conf_sha" "${model:-default}" "$setup_state" "$env_sha" "$cmd_sha" "$settings_sha" || status=2
  [ "${GOLDFISH_KEEP:-0}" = 1 ] || rm -rf "$work"
  exit "$status"
}
stop_group() {
  local p=$1
  kill -TERM -- "-$p" 2>/dev/null || return 0
  for _ in 1 2 3 4 5 6 7 8 9 10; do kill -0 -- "-$p" 2>/dev/null || return 0; sleep 1; done
  kill -KILL -- "-$p" 2>/dev/null
}
# shellcheck disable=SC2329  # called by the EXIT trap
finish() {
  local status=$?
  trap '' INT TERM HUP
  [ -z "$watch" ] || kill "$watch" 2>/dev/null
  [ -z "$pid" ] || stop_group "$pid"
  record_and_exit "${result:-not-run}" "$status"
}
trap finish EXIT
fail() {
  result=$1
  printf 'REVIEW DID NOT RUN: %s\n' "$2" > "$report"
  echo "goldfish: $2 (log: $log)" >&2
  exit 1
}
trap 'fail interrupted "goldfish.sh was interrupted"' INT TERM HUP

(
  sp=
  trap 'kill "$sp" 2>/dev/null; exit 0' TERM
  end=$((SECONDS + timeout))
  while [ "$SECONDS" -lt "$end" ]; do
    if ! kill -0 "$parent" 2>/dev/null; then
      job=$(cat "$work/job" 2>/dev/null)
      [ -z "$job" ] || kill -KILL -- "-$job" 2>/dev/null
      printf 'REVIEW DID NOT RUN: goldfish.sh was killed\n' > "$report"
      record_and_exit killed 0
    fi
    sleep 1 & sp=$!
    wait "$sp"
  done
  touch "$work/timed-out"
  job=
  while [ -z "$job" ] && kill -0 "$parent" 2>/dev/null; do
    job=$(cat "$work/job" 2>/dev/null)
    [ -n "$job" ] || { sleep 1 & sp=$!; wait "$sp"; }
  done
  [ -n "$job" ] || exit 0
  kill -TERM -- "-$job" 2>/dev/null
  sleep 10 & sp=$!
  wait "$sp"
  kill -KILL -- "-$job" 2>/dev/null
) &
watch=$!

g() { git -C "$work/repo" -c user.name=goldfish -c user.email=goldfish@localhost \
  -c commit.gpgsign=false -c core.hooksPath=/dev/null "$@"; }

if [ -n "$base_tree" ]; then
  "$here/snap.sh" export "$base_tree" "$work/repo" >>"$log" 2>&1 || fail export-failed "could not export base $base"
  { g init -q && g add -A -f && g commit -q --allow-empty -m base; } >>"$log" 2>&1 || fail export-failed "could not commit the base"
  find "$work/repo" -mindepth 1 -maxdepth 1 ! -name .git -exec rm -rf {} +
  "$here/snap.sh" export "$snap_tree" "$work/repo" >>"$log" 2>&1 || fail export-failed "could not export snapshot $snap"
else
  "$here/snap.sh" export "$snap_tree" "$work/repo" >>"$log" 2>&1 || fail export-failed "could not export snapshot $snap"
  g init -q >>"$log" 2>&1 || fail export-failed "could not create the copy's git repository"
fi
{ g add -A -f && g commit -q --allow-empty -m reviewed; } >>"$log" 2>&1 || fail export-failed "could not commit the snapshot"

timed_out() { [ -e "$work/timed-out" ]; }
! timed_out || fail timeout "copying the snapshot took longer than ${timeout}s"
case "$setup_state" in
  skipped) echo "setup command: skipped for this review" > "$work/setup.log" ;;
  none) echo "setup command: none" > "$work/setup.log" ;;
  ran)
    (cd "$work/repo" && exec env -i ${keep[@]+"${keep[@]}"} TMPDIR="$work/tmp" GOLDFISH_MAIN="$main" bash -c "$setup") \
      </dev/null > "$work/setup.out" 2>&1 &
    pid=$!
    setup_start=$SECONDS
    echo "$pid" > "$work/job"
    wait "$pid"
    src=$?
    setup_secs=$((SECONDS - setup_start))
    stop_group "$pid"
    pid=
    rm -f "$work/job"
    {
      printf 'setup command: %s\n' "$setup"
      cat "$work/setup.out"
      [ ! -s "$work/setup.out" ] || [ -z "$(tail -c 1 "$work/setup.out")" ] || echo
      printf 'setup exit: %s after %ss\n' "$src" "$setup_secs"
    } > "$work/setup.log"
    cat "$work/setup.log" >>"$log"
    ! timed_out || fail timeout "scratch setup did not finish within ${timeout}s"
    [ "$src" -eq 0 ] || fail setup-failed "scratch setup exited $src; fix the setup command and run again"
    ;;
esac
[ ! -e "$work/repo/.goldfish-inputs" ] || fail setup-failed "the scratch setup created .goldfish-inputs, which is reserved"
mkdir -p "$work/repo/.goldfish-inputs"
for f in ${inputs[@]+"${inputs[@]}"}; do cp "$f" "$work/repo/.goldfish-inputs/"; done
for p in ${diff_pairs[@]+"${diff_pairs[@]}"}; do
  a=${p% *}; b=${p#* }
  (cd "$main" && "$here/snap.sh" diff "$a" "$b") > "$work/repo/.goldfish-inputs/diff-${a:0:12}-${b:0:12}.txt" 2>>"$log" \
    || fail export-failed "could not write the diff $a -> $b"
done
if [ -n "$chain" ]; then
  prev=
  for c in ${chain_lines[@]+"${chain_lines[@]}"}; do
    t=${c%% *}; label=${c#* }
    echo "$label $t"
    if [ -n "$prev" ]; then
      (cd "$main" && "$here/snap.sh" names "$prev" "$t") | sed 's/^/    changed: /' \
        || fail export-failed "could not list the paths changed before $label"
    fi
    prev=$t
  done > "$work/repo/.goldfish-inputs/chain.txt"
fi
cp "$work/setup.log" "$work/repo/.goldfish-inputs/setup.log"
printf '.goldfish-inputs/\n' >> "$work/repo/.git/info/exclude"
cd / || fail export-failed "could not leave the main working tree"
[ "$(seal)" = "$sealed" ] || fail tampered "the brief or an input file changed before the reviewer started"
! timed_out || fail timeout "scratch setup took longer than ${timeout}s"

echo "== reviewer start $(date -u +%FT%TZ)" >>"$log"
(
  cd "$work/repo" || exit 1
  exec env -i ${keep[@]+"${keep[@]}"} TMPDIR="$work/tmp" "$review_python" -I "$settings" "${args[@]}" < "$brief"
) > "$work/report.tmp" 2>>"$log" &
pid=$!
echo "$pid" > "$work/job"
result=started
wait "$pid"
rc=$?
stop_group "$pid"
pid=
echo "== reviewer exit $rc $(date -u +%FT%TZ)" >>"$log"
! timed_out || fail timeout "reviewer timed out after ${timeout}s"
[ "$(seal)" = "$sealed" ] || fail tampered "the brief or an input file changed while the reviewer ran"
[ "$rc" -ne 79 ] || fail session-stopped "native session stopped; no fallback"
if [ -z "$native" ] && [ "$rc" -eq 78 ]; then
  fail subscription-required "Claude subscription required; sign in with /login and check /status. No API fallback."
fi
[ "$rc" -eq 0 ] || fail "exit-$rc" "reviewer exited $rc"
[ -s "$work/report.tmp" ] || fail empty "reviewer returned nothing"
last=$(awk 'NF { l = $0 } END { print l }' "$work/report.tmp" | tr -d '\r*_`#> .')
if [ "$last" != ENDOFREVIEW ]; then
  cp "$work/report.tmp" "$report.incomplete"
  fail incomplete "the reviewer's answer does not end with END OF REVIEW; it is kept as $arg_report.incomplete"
fi
[ "$(awk 'NF { n++ } END { print n + 0 }' "$work/report.tmp")" -ge 2 ] || fail empty "reviewer returned nothing before END OF REVIEW"
if [ "$ready" = 1 ] && ! awk '{ sub(/\r$/, "") } NF { line[++n] = $0 } END { exit !(n == 2 && line[1] == "ready" && line[2] == "END OF REVIEW") }' "$work/report.tmp"; then
  cp "$work/report.tmp" "$report.incomplete"
  fail not-ready "expected ready then END OF REVIEW; reply kept as $arg_report.incomplete"
fi
mv "$work/report.tmp" "$report" || { result=not-run; exit 2; }
result=ok
exit 0
