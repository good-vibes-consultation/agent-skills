#!/usr/bin/env python3
"""
PostToolUse(Edit|Write) hook (Claude Code; Codex apply_patch) — keep instruction files within their line budget.

Applies to CLAUDE.md, CLAUDE.local.md and AGENTS.md inside a workspace. The budget is
`claude_md_max_lines` in the repos.md json fence (default 200, the documented guidance).
An edit that leaves the file over budget AND did not shrink it is blocked with instructions
to move content into profiles, path-scoped rules, or docs. Shrinking an over-budget file is
always allowed, so a diet is never blocked by its own guard.

exit 0 — within budget, shrank, not an instruction file, or no workspace
exit 2 — over budget and grew (or not git-tracked, so growth cannot be told)
"""

import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness_profile import edited_paths, find_workspace, json_config  # noqa: E402

NAMES = {"CLAUDE.md", "CLAUDE.local.md", "AGENTS.md"}


def numstat(path: Path) -> tuple[int, int] | None:
    """(added, deleted) vs HEAD for a git-tracked file, else None."""
    try:
        r = subprocess.run(["git", "-C", str(path.parent), "diff", "--numstat", "HEAD", "--", path.name],
                           capture_output=True, text=True, timeout=5)
        if r.returncode != 0:
            return None
        tracked = subprocess.run(["git", "-C", str(path.parent), "ls-files", "--error-unmatch", path.name],
                                 capture_output=True, text=True, timeout=5).returncode == 0
        if not tracked:
            return None
        if not r.stdout.strip():
            return (0, 0)
        a, d, _ = r.stdout.split("\t", 2)
        return (int(a) if a.isdigit() else 0, int(d) if d.isdigit() else 0)
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def check_one(path: Path) -> str:
    if path.name not in NAMES or not path.is_file() or find_workspace(path) is None:
        return ""
    budget = int(json_config(path, "repos").get("claude_md_max_lines", 200))
    lines = sum(1 for _ in path.open(encoding="utf-8", errors="replace"))
    if lines <= budget:
        return ""
    stat = numstat(path)
    if stat is not None and stat[1] > stat[0]:
        return ""  # net shrink of an over-budget file: allowed
    how = "" if stat is None else f" (this edit: +{stat[0]} / -{stat[1]} lines vs HEAD)"
    return (f"{path} is {lines} lines, over its {budget}-line budget{how}.\n"
            "Instruction files hold pointers and hard rules only. Move what you added into "
            ".claude/profiles/<concern>.md (project facts), .claude/rules/<topic>.md with a `paths:` "
            "glob (lazy, file-scoped), a memory file (session learnings), or docs/. Then shorten the "
            "file below budget; a net shrink is always accepted.")


def main() -> int:
    try:
        data = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        return 0
    problems = [m for m in (check_one(p) for p in edited_paths(data)) if m]
    if not problems:
        return 0
    print("\n\n".join(problems), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
