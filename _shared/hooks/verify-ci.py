#!/usr/bin/env python3
"""
PostToolUse(Bash) hook (Claude Code and Codex) — enforce CI verification after commits and pushes.

After `git commit`: flag tracked source files left modified-but-unstaged (an incomplete stage).
After `git push`: if the branch has a PR, read its checks and compare against the workspace
profile's required check names (`repos.md` json fence, `required_checks`); report red or
pending required checks and require a green result before the task is treated as done.
Without a PR, fall back to the latest workflow run on the branch.

Only repositories inside a workspace with `.claude/profiles/` are governed; elsewhere exit 0.

exit 0 — nothing to flag
exit 2 — stderr carries the action Claude must take
"""

import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness_profile import find_workspace, required_checks  # noqa: E402

SOURCE_EXTENSIONS = {".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".go", ".py", ".rb", ".tf"}
GIT_TIMEOUT = 10
GH_TIMEOUT = 25
GOOD = {"SUCCESS", "SKIPPED", "NEUTRAL"}


def _run(cmd: list, cwd: Path | None, timeout: int) -> str:
    try:
        r = subprocess.run(cmd, cwd=str(cwd) if cwd else None, capture_output=True, text=True, timeout=timeout)
        return r.stdout if r.returncode == 0 else ""
    except (subprocess.SubprocessError, OSError):
        return ""


def git(repo: Path, *args: str) -> str:
    return _run(["git", "-C", str(repo), *args], None, GIT_TIMEOUT).strip()


def git_subcommands(command: str) -> set:
    found = set()
    for segment in re.split(r"&&|\|\||;|\|", command):
        tokens = segment.strip().split()
        if not tokens or tokens[0] != "git":
            continue
        i = 1
        while i < len(tokens) and tokens[i].startswith("-"):
            i += 2 if tokens[i] in ("-C", "-c") else 1
        if i < len(tokens):
            found.add(tokens[i])
    return found


def find_repo(data: dict, command: str) -> Path | None:
    candidates = []
    for pat in (r"git\s+-C\s+(\S+)", r"\bcd\s+(\S+)"):
        m = re.search(pat, command)
        if m:
            candidates.append(m.group(1))
    if data.get("cwd"):
        candidates.append(data["cwd"])
    for raw in candidates:
        p = Path(raw.strip("'\""))
        if not p.is_absolute():
            p = Path(data.get("cwd", ".")) / p
        top = git(p, "rev-parse", "--show-toplevel")
        if top:
            return Path(top)
    return None


def check_incomplete_commit(repo: Path) -> int:
    leftovers = []
    for line in _run(["git", "-C", str(repo), "status", "--porcelain"], None, GIT_TIMEOUT).splitlines():
        if len(line) >= 3 and line[1] in ("M", "D") and Path(line[3:]).suffix in SOURCE_EXTENSIONS:
            leftovers.append(line[3:])
    if not leftovers:
        return 0
    print("Commit made, but these tracked SOURCE files are still modified and UNSTAGED:\n"
          + "\n".join(f"  - {p}" for p in leftovers)
          + "\n\nIf they belong in the commit, the stage was incomplete — stage them and "
            "`git commit --amend`, then re-verify. If the split is intentional, proceed.", file=sys.stderr)
    return 2


def pr_checks(repo: Path, branch: str) -> tuple[dict | None, list[dict]]:
    out = _run(["gh", "pr", "view", branch, "--json", "number,url,state,isDraft,statusCheckRollup"], repo, GH_TIMEOUT)
    if not out:
        return None, []
    try:
        pr = json.loads(out)
    except json.JSONDecodeError:
        return None, []
    if pr.get("state") != "OPEN":
        return None, []
    checks = []
    for c in pr.get("statusCheckRollup") or []:
        name = c.get("name") or c.get("context") or ""
        state = (c.get("conclusion") or c.get("state") or "PENDING").upper()
        checks.append({"name": name, "state": state})
    return pr, checks


def check_push_ci(repo: Path) -> int:
    branch = git(repo, "rev-parse", "--abbrev-ref", "HEAD")
    if not branch:
        return 0
    required = required_checks(repo, repo)
    pr, checks = pr_checks(repo, branch)

    if pr and required:
        by_name = {c["name"]: c["state"] for c in checks}
        red = [n for n in required if by_name.get(n, "").upper() in {"FAILURE", "TIMED_OUT", "CANCELLED", "ERROR"}]
        pending = [n for n in required if by_name.get(n, "PENDING").upper() not in GOOD | {"FAILURE", "TIMED_OUT", "CANCELLED", "ERROR"}]
        if red:
            print(f"Required check(s) RED on PR #{pr['number']} ({pr['url']}): {', '.join(red)}\n"
                  "Fix and push again. A PR with a red required check is never marked ready or "
                  "presented for review.", file=sys.stderr)
            return 2
        if pending:
            print(f"Required check(s) still running on PR #{pr['number']}: {', '.join(pending)}\n"
                  f"Wait for them: gh pr checks {pr['number']} --watch\n"
                  "Do not treat the task as done, mark the PR ready, or move the ticket until every "
                  "required check is green.", file=sys.stderr)
            return 2
        return 0

    # No PR yet, or no profile: fall back to the latest run on the branch.
    out = _run(["gh", "run", "list", "--branch", branch, "--limit", "1",
                "--json", "databaseId,headSha,status,conclusion,workflowName,url"], repo, GH_TIMEOUT)
    runs = json.loads(out) if out else []
    run = runs[0] if runs else {}
    head = git(repo, "rev-parse", "HEAD")
    if run and run.get("headSha") == head and run.get("status") == "completed" and run.get("conclusion") not in ("success", "skipped", None, ""):
        print(f"CI FAILED for the pushed commit — '{run.get('workflowName')}' concluded '{run.get('conclusion')}'.\n"
              f"{run.get('url')}\nInspect: gh run view {run.get('databaseId')} --log-failed — fix and re-push.", file=sys.stderr)
        return 2
    watch = f"gh run watch {run['databaseId']} --exit-status" if run.get("databaseId") else "gh pr checks --watch"
    note = "" if required else " (no required_checks in the repos.md profile — add them so this hook can name them)"
    print(f"Pushed '{branch}'. CI runs now — confirm it is GREEN before treating this task as done{note}:\n  {watch}",
          file=sys.stderr)
    return 2


def main() -> None:
    try:
        data = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        sys.exit(0)
    if data.get("tool_name") != "Bash":
        sys.exit(0)
    command = data.get("tool_input", {}).get("command", "")
    subs = git_subcommands(command)
    if not subs & {"commit", "push"}:
        sys.exit(0)
    repo = find_repo(data, command)
    if not repo or find_workspace(repo) is None:
        sys.exit(0)
    sys.exit(check_push_ci(repo) if "push" in subs else check_incomplete_commit(repo))


if __name__ == "__main__":
    main()
