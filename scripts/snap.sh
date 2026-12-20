#!/usr/bin/env bash
# Snapshots of the working tree for spec-gates, without commits.
#
#   snap.sh take                        Print a snapshot id (a git tree) of the working tree now:
#                                       tracked and untracked files, .gitignore respected.
#                                       Does not touch HEAD, branches, the real index or the files.
#                                       Every snapshot made here is kept from git gc by a ref under
#                                       refs/spec-gates/.
#   snap.sh overlay <A> <path>...       Print a snapshot id: snapshot A with the given paths taken
#                                       from the working tree now (added, changed or deleted).
#   snap.sh put <A> <path> <file>       Print a snapshot id: snapshot A with <path> holding the
#                                       content of <file> (for example a stub kept outside the tree).
#   snap.sh diff <A> [<B>] [-- path...] Diff from snapshot A to snapshot B (default: the tree now).
#                                       Without paths it leaves out <SPEC_DIR>/*/reviews/, status.md
#                                       and done.md, which hold the main agent's notes and earlier
#                                       review results. Warns on stderr when a submodule changed or
#                                       the diff is empty.
#   snap.sh names <A> [<B>] [-- path...] List the changed paths only, same exclusions as diff.
#   snap.sh files <A> [<B>] [-- path...] List the added or changed files only (no deletions), same
#                                       exclusions as diff: the list a test or mutation tool takes.
#                                       names and files refuse a changed path holding a quote,
#                                       backslash, tab or newline, which a line list cannot carry.
#   snap.sh restore <A> <path>...       Make the given paths in the working tree match snapshot A:
#                                       files are written from A, files A lacks are deleted.
#                                       Binary-safe. Fails, changing nothing, if a path is in
#                                       neither A nor the working tree.
#   snap.sh merge <O> <T> <path>...     Apply the change from snapshot O to snapshot T, for the given
#                                       paths, onto the working tree as a three-way merge, keeping
#                                       later edits, the executable bit included. Lists conflicts on
#                                       stderr and exits 1 if any.
#   snap.sh export <A> <dir>            Write snapshot A's files into a directory that is empty or
#                                       holds only .git, without <SPEC_DIR>/*/reviews/, status.md
#                                       and done.md. Initialized submodules are filled in at the
#                                       commit snapshot A records for them.
#   snap.sh release                     Delete the refs that keep snapshots, so git gc can prune
#                                       them. Only once no record still needs them.
#
# Paths are from the repository root and are taken literally: no wildcards. A single "-" in place
# of the paths reads them from stdin, one per line; an empty list there changes nothing (overlay
# prints A unchanged). Renames show as a deletion and an addition. SPEC_DIR defaults to "specs".
# Limits: a submodule appears only as a commit pointer, so changes inside it are not in the diff;
# spec-gates does not edit inside submodules.
set -euo pipefail
unset CDPATH

root=$(git rev-parse --show-toplevel)
spec_dir=${SPEC_DIR:-specs}
while [ "${spec_dir%/}" != "$spec_dir" ]; do spec_dir=${spec_dir%/}; done
excludes=(":(glob,exclude)$spec_dir/*/reviews/**" ":(glob,exclude)$spec_dir/*/status.md" ":(glob,exclude)$spec_dir/*/done.md")

g() { git -C "$root" "$@"; }
keep() { g update-ref "refs/spec-gates/$1" "$1"; printf '%s\n' "$1"; }

read_paths() {
  paths=()
  if [ $# -eq 1 ] && [ "$1" = - ]; then
    local line
    while IFS= read -r line || [ -n "$line" ]; do
      [ -z "$line" ] || paths+=("$line")
    done
  else
    paths=("$@")
    [ ${#paths[@]} -gt 0 ] || { echo "snap.sh: no paths given" >&2; exit 2; }
  fi
  specs=()
  local p
  for p in ${paths[@]+"${paths[@]}"}; do specs+=(":(literal)$p"); done
}

clear_flags() {
  local idx=$1 flagged=() entry
  while IFS= read -r -d '' entry; do
    case "${entry%% *}" in
      [a-z]|S) flagged+=("${entry#* }") ;;
    esac
  done < <(GIT_INDEX_FILE="$idx" g ls-files -v -z)
  if [ ${#flagged[@]} -gt 0 ]; then
    # Two calls: update-index applies only the first of these flags when both are given.
    printf '%s\0' "${flagged[@]}" | GIT_INDEX_FILE="$idx" g update-index -z --no-assume-unchanged --stdin
    printf '%s\0' "${flagged[@]}" | GIT_INDEX_FILE="$idx" g update-index -z --no-skip-worktree --stdin
  fi
}

take() {
  local tmp idx real
  tmp=$(mktemp -d)
  idx="$tmp/index"
  real=$(g rev-parse --path-format=absolute --git-path index)
  if [ -f "$real" ]; then
    cp "$real" "$idx"
    clear_flags "$idx"
  fi
  GIT_INDEX_FILE="$idx" g add -A
  GIT_INDEX_FILE="$idx" g write-tree
  rm -rf "$tmp"
}

overlay() {
  local base=$1 tmp idx
  shift
  read_paths "$@"
  if [ ${#specs[@]} -eq 0 ]; then g rev-parse --verify -q "$base^{tree}"; return; fi
  tmp=$(mktemp -d)
  idx="$tmp/index"
  GIT_INDEX_FILE="$idx" g read-tree "$base"
  GIT_INDEX_FILE="$idx" g add -A -- "${specs[@]}"
  GIT_INDEX_FILE="$idx" g write-tree
  rm -rf "$tmp"
}

put() {
  local base=$1 path=$2 file=$3 tmp idx sha mode=100644
  [ -f "$file" ] || { echo "snap.sh: no file $file" >&2; exit 2; }
  [ ! -x "$file" ] || mode=100755
  sha=$(g hash-object -w --stdin < "$file")
  tmp=$(mktemp -d)
  idx="$tmp/index"
  GIT_INDEX_FILE="$idx" g read-tree "$base"
  GIT_INDEX_FILE="$idx" g update-index --add --cacheinfo "$mode,$sha,$path"
  GIT_INDEX_FILE="$idx" g write-tree
  rm -rf "$tmp"
}

fill_submodules() {
  local tree=$1 dest=$2 mode sha path tmp
  g ls-tree -r -z "$tree" | while IFS= read -r -d '' entry; do
    mode=${entry%% *}
    [ "$mode" = 160000 ] || continue
    sha=$(printf '%s' "$entry" | cut -d' ' -f3 | cut -f1)
    path=${entry#*$'\t'}
    if git -C "$root/$path" rev-parse --git-dir >/dev/null 2>&1 && git -C "$root/$path" cat-file -e "$sha^{tree}" 2>/dev/null; then
      tmp=$(mktemp -d)
      mkdir -p "$dest/$path"
      GIT_INDEX_FILE="$tmp/index" git -C "$root/$path" read-tree "$sha"
      GIT_INDEX_FILE="$tmp/index" git -C "$root/$path" checkout-index -a --prefix="$dest/$path/"
      rm -rf "$tmp"
    else
      echo "snap.sh: submodule $path is not initialized or lacks commit $sha; left empty in the export" >&2
    fi
  done
}

restore() {
  local a=$1 tmp idx name p missing=()
  shift
  read_paths "$@"
  [ ${#specs[@]} -gt 0 ] || return 0
  for p in "${paths[@]}"; do
    [ -e "$root/$p" ] || [ -L "$root/$p" ] || [ -n "$(g ls-tree -r --name-only "$a" -- ":(literal)$p")" ] || missing+=("$p")
  done
  if [ ${#missing[@]} -gt 0 ]; then
    printf 'snap.sh: in neither the snapshot nor the working tree: %s\n' "${missing[@]}" >&2
    exit 1
  fi
  tmp=$(mktemp -d)
  idx="$tmp/index"
  GIT_INDEX_FILE="$idx" g read-tree "$a"
  while IFS= read -r -d '' name; do
    if GIT_INDEX_FILE="$idx" g ls-files --error-unmatch -- ":(literal)$name" >/dev/null 2>&1; then
      GIT_INDEX_FILE="$idx" g checkout-index -f -- "$name"
    else
      rm -f -- "$root/$name"
    fi
  done < <(g diff --no-ext-diff --no-renames --name-only -z "$a" "$(take)" -- "${specs[@]}")
  rm -rf "$tmp"
}

entry_of() {
  local e
  e=$(g ls-tree -z "$1" -- ":(literal)$2" | tr -d '\0')
  [ -n "$e" ] || return 1
  e_mode=${e%% *}
  e_sha=$(printf '%s' "$e" | cut -d' ' -f3 | cut -f1)
}

write_blob() {
  mkdir -p "$(dirname "$root/$1")"
  g cat-file --filters --path="$1" "$2" > "$root/$1"
  if [ "$3" = 100755 ]; then chmod +x "$root/$1"; else chmod -x "$root/$1"; fi
}

merge_mode() {
  local want
  if [ $in_o = 1 ] && [ "$o_mode" = "$t_mode" ]; then want=$here_mode
  elif [ "$here_mode" = "$t_mode" ] || { [ $in_o = 1 ] && [ "$here_mode" = "$o_mode" ]; }; then want=$t_mode
  else
    conflicts+=("$name: executable bit changed both here and in $t, left as it is here")
    want=$here_mode
  fi
  if [ "$want" = 100755 ]; then chmod +x "$f"; else chmod -x "$f"; fi
}

merge() {
  local o=$1 t=$2 name f in_o in_t o_mode o_sha t_mode t_sha here here_mode r tmp conflicts=()
  shift 2
  read_paths "$@"
  [ ${#specs[@]} -gt 0 ] || return 0
  tmp=$(mktemp -d)
  while IFS= read -r -d '' name; do
    f="$root/$name"
    in_o=0; in_t=0
    if entry_of "$o" "$name"; then in_o=1; o_mode=$e_mode; o_sha=$e_sha; fi
    if entry_of "$t" "$name"; then in_t=1; t_mode=$e_mode; t_sha=$e_sha; fi
    if { [ $in_o = 1 ] && [ "$o_mode" != 100644 ] && [ "$o_mode" != 100755 ]; } || { [ $in_t = 1 ] && [ "$t_mode" != 100644 ] && [ "$t_mode" != 100755 ]; } || [ -L "$f" ]; then
      conflicts+=("$name: not a regular file, left as it is")
      continue
    fi
    if [ $in_t = 0 ]; then
      if [ ! -e "$f" ]; then continue; fi
      if [ $in_o = 1 ] && [ "$(g hash-object -- "$name")" = "$o_sha" ]; then rm -f -- "$f"; continue; fi
      conflicts+=("$name: deleted in $t but changed here, left as it is")
      continue
    fi
    if [ ! -e "$f" ]; then
      if [ $in_o = 0 ]; then write_blob "$name" "$t_sha" "$t_mode"; continue; fi
      conflicts+=("$name: changed in $t but deleted here, left deleted")
      continue
    fi
    here=$(g hash-object -- "$name")
    here_mode=100644
    [ ! -x "$f" ] || here_mode=100755
    if [ "$here" = "$t_sha" ]; then merge_mode; continue; fi
    if [ $in_o = 1 ] && [ "$here" = "$o_sha" ]; then write_blob "$name" "$t_sha" "$t_mode"; merge_mode; continue; fi
    : > "$tmp/base"
    [ $in_o = 0 ] || g cat-file blob "$o_sha" > "$tmp/base"
    g cat-file blob "$t_sha" > "$tmp/theirs"
    r=0
    git merge-file -L here -L "$o" -L "$t" "$f" "$tmp/base" "$tmp/theirs" 2>/dev/null || r=$?
    if [ $r -ge 128 ]; then
      conflicts+=("$name: could not merge (binary?), left as it is")
    elif [ $r -gt 0 ]; then
      conflicts+=("$name: conflict markers written")
    else
      merge_mode
    fi
  done < <(g diff --no-ext-diff --no-renames --name-only -z "$o" "$t" -- "${specs[@]}")
  rm -rf "$tmp"
  if [ ${#conflicts[@]} -gt 0 ]; then
    printf 'snap.sh: conflict: %s\n' "${conflicts[@]}" >&2
    exit 1
  fi
}

cmd=${1:-}
case "$cmd" in
  take)
    t=$(take)
    keep "$t"
    ;;
  overlay)
    [ $# -ge 3 ] || { echo "usage: snap.sh overlay <A> <path>..." >&2; exit 2; }
    base=$2; shift 2
    t=$(overlay "$base" "$@")
    keep "$t"
    ;;
  put)
    [ $# -eq 4 ] || { echo "usage: snap.sh put <A> <path> <file>" >&2; exit 2; }
    t=$(put "$2" "$3" "$4")
    keep "$t"
    ;;
  restore)
    [ $# -ge 3 ] || { echo "usage: snap.sh restore <A> <path>..." >&2; exit 2; }
    a=$2; shift 2
    restore "$a" "$@"
    ;;
  merge)
    [ $# -ge 4 ] || { echo "usage: snap.sh merge <O> <T> <path>..." >&2; exit 2; }
    o=$2; t=$3; shift 3
    merge "$o" "$t" "$@"
    ;;
  diff|names|files)
    [ $# -ge 2 ] || { echo "usage: snap.sh $cmd <A> [<B>] [-- path...]" >&2; exit 2; }
    a=$2; shift 2
    if [ $# -gt 0 ] && [ "$1" != "--" ]; then b=$1; shift; else b=$(take); fi
    if [ $# -gt 0 ] && [ "$1" = "--" ]; then
      shift
      read_paths "$@"
      [ ${#specs[@]} -gt 0 ] || exit 0
    else
      specs=(. "${excludes[@]}")
    fi
    case "$cmd" in
      names|files)
        filter=; [ "$cmd" = names ] || filter=--diff-filter=d
        list=$(g -c core.quotePath=false diff --no-ext-diff --no-renames $filter --name-only "$a" "$b" -- "${specs[@]}")
        bad=$(printf '%s\n' "$list" | grep '^"' | head -n 1 || true)
        if [ -n "$bad" ]; then
          echo "snap.sh: the changed path $bad holds a quote, backslash, tab or newline, which a path list cannot carry; ask the user to rename it" >&2
          exit 1
        fi
        [ -z "$list" ] || printf '%s\n' "$list"
        exit 0 ;;
    esac
    g diff --no-ext-diff --no-renames --no-textconv --raw "$a" "$b" -- "${specs[@]}" | while IFS= read -r line; do
      case "$line" in
        :160000*|":"??????" 160000"*) echo "snap.sh: submodule changed: ${line##*$'\t'} (spec-gates does not edit inside submodules)" >&2 ;;
      esac
    done
    # shellcheck disable=SC2016  # git submodule foreach expands $displaypath itself
    g submodule foreach --quiet --recursive \
      'test -z "$(git status --porcelain)" || echo "snap.sh: submodule has uncommitted changes: $displaypath (spec-gates does not edit inside submodules)" >&2' 2>&1 >/dev/null | cat >&2
    if g diff --quiet --no-ext-diff --no-renames "$a" "$b" -- "${specs[@]}"; then
      echo "snap.sh: empty diff (check the snapshot ids and that paths are from the repository root)" >&2
    else
      g -c core.quotePath=false diff --no-ext-diff --no-renames --no-textconv --text --no-color \
        --src-prefix=a/ --dst-prefix=b/ "$a" "$b" -- "${specs[@]}"
    fi
    ;;
  export)
    [ $# -eq 3 ] || { echo "usage: snap.sh export <A> <dir>" >&2; exit 2; }
    mkdir -p "$3"
    [ -z "$(find "$3" -mindepth 1 -maxdepth 1 ! -name .git -print -quit)" ] ||{ echo "export: $3 holds files other than .git" >&2; exit 2; }
    # read-tree + checkout-index, not git archive: archive drops export-ignore files.
    tmp=$(mktemp -d)
    dest=$(cd "$3" && pwd)
    GIT_INDEX_FILE="$tmp/index" g read-tree "$2"
    GIT_INDEX_FILE="$tmp/index" g checkout-index -a --prefix="$dest/"
    rm -rf "$tmp"
    fill_submodules "$2" "$dest"
    if [ -d "$dest/$spec_dir" ]; then
      find "$dest/$spec_dir" -mindepth 2 -maxdepth 2 \( -name reviews -o -name status.md -o -name done.md \) -exec rm -rf {} +
    fi
    ;;
  release)
    g for-each-ref --format='delete %(refname)' refs/spec-gates/ | g update-ref --stdin
    ;;
  *)
    awk 'NR == 1 { next } /^#/ { print; next } { exit }' "$0" >&2
    exit 2
    ;;
esac
