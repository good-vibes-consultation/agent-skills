#!/usr/bin/env python3
"""
Stop hook (Claude Code and Codex) — workspace-aware, cheap, and never more than one nudge per turn.

Replaces the per-turn "reflect and update CLAUDE.md" prompt. Two checks, in order:

1. CI guard (every turn). If cwd is inside a workspace repo whose branch has an OPEN,
   non-draft PR with a RED required check (names from repos.md), block the stop: a red PR is
   a fix loop, never a review request.
2. Learning nudge (once per session). If this session edited code files inside the
   workspace, remind Claude once to save non-derivable facts as memory files and to touch
   CLAUDE.md only for a one-line architectural decision within its line budget.

Outside a workspace, or when `stop_hook_active` is already true, it exits 0.

exit 0 — allow the stop
exit 2 — block with the reason on stderr (Claude continues)
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness_profile import find_workspace, json_config, required_checks  # noqa: E402

GH_TIMEOUT = 20
RED = {"FAILURE", "TIMED_OUT", "CANCELLED", "ERROR"}
CODE_SUFFIXES = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".go", ".py", ".rb", ".tf", ".rs", ".kt", ".swift", ".java")
MARKER_DIR = Path(os.environ.get("TMPDIR", "/tmp")) / "claude-stop-guard"


def git_top(path: Path) -> Path | None:
    try:
        r = subprocess.run(["git", "-C", str(path), "rev-parse", "--show-toplevel"], capture_output=True, text=True, timeout=5)
        return Path(r.stdout.strip()) if r.returncode == 0 and r.stdout.strip() else None
    except (OSError, subprocess.SubprocessError):
        return None


def red_required_checks(repo: Path) -> tuple[dict | None, list[str]]:
    required = required_checks(repo, repo)
    if not required:
        return None, []
    try:
        r = subprocess.run(["gh", "pr", "view", "--json", "number,url,state,isDraft,statusCheckRollup"],
                           cwd=str(repo), capture_output=True, text=True, timeout=GH_TIMEOUT)
        pr = json.loads(r.stdout) if r.returncode == 0 and r.stdout.strip() else None
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError):
        pr = None
    if not pr or pr.get("state") != "OPEN" or pr.get("isDraft"):
        return None, []
    states = {(c.get("name") or c.get("context") or ""): (c.get("conclusion") or c.get("state") or "").upper()
              for c in pr.get("statusCheckRollup") or []}
    return pr, [n for n in required if states.get(n, "") in RED]


def edited_code_in_workspace(transcript: Path, workspace: Path) -> int:
    """Count Edit/Write tool calls on code files under the workspace in this session's transcript."""
    if not transcript.is_file():
        return 0
    ws = str(workspace.resolve())
    pat = re.compile(r'"file_path"\s*:\s*"(' + re.escape(ws) + r'[^"]*)"')
    n = 0
    try:
        with transcript.open(encoding="utf-8", errors="replace") as fh:
            for line in fh:
                if '"name":"Edit"' not in line and '"name":"Write"' not in line and '"name": "Edit"' not in line and '"name": "Write"' not in line:
                    continue
                for m in pat.finditer(line):
                    if m.group(1).endswith(CODE_SUFFIXES) and "/.claude/" not in m.group(1):
                        n += 1
    except OSError:
        return 0
    return n


def main() -> int:
    try:
        data = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        return 0
    if data.get("stop_hook_active"):
        return 0
    cwd = Path(data.get("cwd") or os.getcwd())
    workspace = find_workspace(cwd)
    if workspace is None:
        return 0

    repo = git_top(cwd)
    if repo is not None:
        pr, red = red_required_checks(repo)
        if red:
            print(f"Do not stop: PR #{pr['number']} ({pr['url']}) is marked ready but required check(s) are RED: "
                  f"{', '.join(red)}.\nFix the failure and push, or convert the PR back to draft "
                  f"(`gh pr ready --undo {pr['number']}`) and say why. A red PR is never handed over for review.",
                  file=sys.stderr)
            return 2

    session = str(data.get("session_id") or "")
    marker = MARKER_DIR / f"{session}.nudged" if session else None
    if marker and marker.exists():
        return 0
    transcript = Path(data.get("transcript_path") or "")
    if edited_code_in_workspace(transcript, workspace) == 0:
        return 0
    if marker:
        try:
            MARKER_DIR.mkdir(parents=True, exist_ok=True)
            marker.touch()
        except OSError:
            pass
    budget = json_config(cwd, "repos").get("claude_md_max_lines", 200)
    print("Before finishing (one reminder per session): if this session learned a fact that is not derivable "
          "from the code and would change a future decision — a trap, an invariant, a decision and its why — "
          "save it as a memory file with a one-line index entry. Do NOT append it to CLAUDE.md. CLAUDE.md "
          f"changes only for a new architectural rule, one or two lines, and the file must stay under {budget} "
          "lines (move detail to .claude/profiles/, .claude/rules/, or docs). If nothing qualifies, stop.",
          file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
