#!/usr/bin/env bash
# install.sh — link these skills into Claude Code and Codex and register the shared hooks.
#
#   ./install.sh             link skills, write hooks into both hosts' config
#   ./install.sh --dry-run   print what would be linked and the resulting hook config; write no link or config
#
# Needs uv (https://docs.astral.sh/uv/); uv provides Python and the locked dependencies in .venv here.
# Safe to re-run. A skill name already present as a real directory (not a link) is left alone.
# Homes can be moved for testing: CLAUDE_HOME (default ~/.claude), AGENTS_HOME (~/.agents),
# CODEX_HOME (~/.codex).
set -euo pipefail

repo="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
claude_home="${CLAUDE_HOME:-$HOME/.claude}"
agents_home="${AGENTS_HOME:-$HOME/.agents}"
codex_home="${CODEX_HOME:-$HOME/.codex}"
dry_run=0
[[ "${1:-}" == "--dry-run" ]] && dry_run=1

uv_bin="$(command -v uv || true)"
[[ -n "$uv_bin" ]] || { echo "install: uv is required (https://docs.astral.sh/uv/getting-started/installation/)" >&2; exit 1; }
"$uv_bin" sync --frozen --no-dev --project "$repo" --quiet

link_into() {
  local root="$1" name target
  [[ $dry_run -eq 1 ]] || mkdir -p "$root"
  for dir in "$repo"/*/; do
    dir="${dir%/}"
    name="$(basename "$dir")"
    [[ "$name" == "_shared" || -f "$dir/SKILL.md" ]] || continue
    target="$root/$name"
    if [[ -e "$target" && ! -L "$target" ]]; then
      echo "install: skipped $target (exists and is not a link)" >&2
      continue
    fi
    if [[ $dry_run -eq 1 ]]; then
      echo "would link $target -> $dir"
    else
      ln -sfn "$dir" "$target"
    fi
  done
}

link_into "$claude_home/skills"
link_into "$agents_home/skills"

merge_args=()
[[ $dry_run -eq 1 ]] && merge_args+=(--dry-run)
"$uv_bin" run --frozen --no-dev --project "$repo" python "$repo/_shared/install/merge_hooks.py" --uv "$uv_bin" --host claude \
  --config "$claude_home/settings.json" --hooks-dir "$repo/_shared/hooks" ${merge_args[@]+"${merge_args[@]}"}
"$uv_bin" run --frozen --no-dev --project "$repo" python "$repo/_shared/install/merge_hooks.py" --uv "$uv_bin" --host codex \
  --config "$codex_home/hooks.json" --hooks-dir "$repo/_shared/hooks" ${merge_args[@]+"${merge_args[@]}"}

[[ $dry_run -eq 1 ]] || echo "install: done. In Codex, trust the hooks once with /hooks."
