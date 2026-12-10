#!/usr/bin/env bash
# promotion-facts.sh: read-only facts for promoting one branch into another in one repo.
#
#   promotion-facts.sh --repo-dir <path> --from origin/uat --to origin/production \
#     [--migrations '<pathspec glob>']... [--infra '<file or pathspec glob>']... [--no-fetch]
#
# Prints: heads and trees, ahead/behind counts, the merge base, whether a real merge
# is clean and byte-identical to the source, whether the target's own changes since the
# merge base are already in the source (the read-tree recipe is safe only then), the
# pull requests named in the range, migrations added with lock flags, and the diff of
# each production-only file. Writes nothing but git objects from `git fetch` and
# `git merge-tree` (no checkout, no refs, no index changes). Bash 3.2 compatible.
set -euo pipefail

usage() { sed -n '2,12p' "$0" | sed 's/^# \{0,1\}//'; exit "${1:-2}"; }

repo=""; from=""; to=""; fetch=1
migrations=(); infra=()
while [ $# -gt 0 ]; do
  case "$1" in
    --repo-dir) repo="$2"; shift 2 ;;
    --from) from="$2"; shift 2 ;;
    --to) to="$2"; shift 2 ;;
    --migrations) migrations+=("$2"); shift 2 ;;
    --infra) infra+=("$2"); shift 2 ;;
    --no-fetch) fetch=0; shift ;;
    -h|--help) usage 0 ;;
    *) echo "unknown argument: $1" >&2; usage ;;
  esac
done
[ -n "$repo" ] && [ -n "$from" ] && [ -n "$to" ] || usage
g() { git -C "$repo" "$@"; }

if [ "$fetch" = 1 ]; then
  for ref in "$from" "$to"; do
    case "$ref" in origin/*) g fetch -q origin "${ref#origin/}" ;; esac
  done
fi

from_sha=$(g rev-parse "$from^{commit}"); to_sha=$(g rev-parse "$to^{commit}")
from_tree=$(g rev-parse "$from^{tree}"); to_tree=$(g rev-parse "$to^{tree}")
base=$(g merge-base "$from" "$to" || true)
ahead=$(g rev-list --count --no-merges "$to..$from")
behind=$(g rev-list --count --no-merges "$from..$to")

echo "## $(basename "$(g rev-parse --show-toplevel)"): $from -> $to"
echo "source  $from  ${from_sha:0:8}  tree ${from_tree:0:8}"
echo "target  $to  ${to_sha:0:8}  tree ${to_tree:0:8}"
echo "merge base  ${base:0:8}"
echo "non-merge commits only in source: $ahead; only in target: $behind"
if [ "$from_tree" = "$to_tree" ]; then
  echo "trees identical: nothing to promote unless history must be recorded"
fi

echo
echo "### Real merge (git merge-tree, nothing checked out)"
if merged=$(g merge-tree --write-tree --name-only "$to" "$from" 2>/dev/null); then
  merged_tree=$(printf '%s\n' "$merged" | head -1)
  echo "clean merge: yes"
  if [ "$merged_tree" = "$from_tree" ]; then
    echo "merged tree byte-identical to source: yes"
  else
    echo "merged tree byte-identical to source: no; files that would differ from the source:"
    g diff --name-only "$from_tree" "$merged_tree" | sed 's/^/  /'
  fi
else
  echo "clean merge: NO; conflicting paths (first 40):"
  printf '%s\n' "$merged" | sed -n '2,/^$/p' | sed '/^$/d' | head -40 | sed 's/^/  /'
fi

echo
echo "### Target's own changes since the merge base"
if [ -z "$base" ]; then
  echo "no merge base: histories are unrelated; stop and ask"
else
  changed=$(g diff --name-only "$base" "$to")
  if [ -z "$changed" ]; then
    echo "target changes contained in source: yes (target has no changes since the merge base)"
  else
    missing=""
    while IFS= read -r f; do
      [ -z "$f" ] && continue
      if ! g diff --quiet "$to" "$from" -- "$f" 2>/dev/null; then missing="$missing$f"$'\n'; fi
    done <<<"$changed"
    if [ -z "$missing" ]; then
      echo "target changes contained in source: yes ($(printf '%s\n' "$changed" | grep -c .) files changed on target, all identical in source)"
    else
      echo "target changes contained in source: NO; target-side content the source lacks:"
      printf '%s' "$missing" | head -40 | sed 's/^/  /'
    fi
  fi
  match=$(g log --format='%H %T' -n 400 "$from" | awk -v t="$to_tree" '$2==t{print substr($1,1,8); exit}' || true)
  echo "target tree equals source commit: ${match:-none in the last 400 (read-tree from the source is not a no-op merge)}"
fi

echo
echo "### Pull requests named in $to..$from"
prs=$(g log --format=%s "$to..$from" | sed -nE 's/^Merge pull request #([0-9]+).*/\1/p; s/.*\(#([0-9]+)\)$/\1/p' | sort -n | uniq)
if [ -z "$prs" ]; then echo "(none)"; else echo "$(printf '%s\n' "$prs" | grep -c .) PRs: $(printf '%s ' $prs)"; fi
echo "(a squash-merged promotion in the source history shows up as one PR: read its body for the feature PRs)"

if [ ${#migrations[@]} -gt 0 ]; then
  echo
  echo "### Migrations added"
  added=$(g diff --name-only --diff-filter=A "$to" "$from" -- "${migrations[@]}")
  if [ -z "$added" ]; then echo "(none)"; fi
  while IFS= read -r f; do
    [ -z "$f" ] && continue
    sql=$(g show "$from:$f" | sed 's/--.*$//')    # comments removed, so prose about CONCURRENTLY is not read as SQL
    flags=""
    has() { grep -Eiq "$1" <<<"$sql"; }
    if grep -Ei 'CREATE[[:space:]]+(UNIQUE[[:space:]]+)?INDEX' <<<"$sql" | grep -Eivq 'CONCURRENTLY'; then flags="$flags index-not-concurrent"; fi
    if has 'ALTER[[:space:]]+TABLE'; then flags="$flags alter-table"; fi
    if has 'ADD[[:space:]]+COLUMN' && has 'NOT[[:space:]]+NULL'; then flags="$flags add-not-null-column"; fi
    if has '^[[:space:]]*(UPDATE|DELETE|INSERT)[[:space:]]'; then flags="$flags data-change"; fi
    if has 'lock_timeout'; then flags="$flags sets-lock_timeout"; fi
    if has 'CREATE[[:space:]]+TABLE'; then flags="$flags new-table"; fi
    echo "  $f:${flags:- (no flags)}"
  done <<<"$added"
  [ -n "$added" ] && echo "  (flags are hints: an index on a table the same migration creates blocks nothing; read each file for the locking note)"
fi

if [ ${#infra[@]} -gt 0 ]; then
  echo
  echo "### Production-only files ($to vs $from)"
  files=$(g diff --name-only "$to" "$from" -- "${infra[@]}")
  if [ -z "$files" ]; then
    echo "identical in source and target: ${infra[*]}"
  else
    g diff "$to" "$from" -- "${infra[@]}"
  fi
fi
