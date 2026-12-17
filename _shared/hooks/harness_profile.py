"""
Workspace profile access for the shared Claude Code / Codex hooks.

A workspace is the nearest ancestor directory (of a file or of cwd) that contains
`.claude/profiles/`. Repo-level profiles under `<repo>/.claude/profiles/` override
workspace sections of the same name. Hooks that find no workspace must exit 0.

Profiles are Markdown. Two things are read by code:
  * backticked regexes under the `## Ticket id pattern` heading of tracker.md
  * a ```json fence anywhere in a profile, merged shallowly (repo over workspace)
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from hook_models import HookPayload, ReposConfig, summarise
from pydantic import ValidationError

PROFILE_DIR = Path(".claude") / "profiles"
_HEADING = re.compile(r"^##\s+(.+?)\s*$")
_FENCE = re.compile(r"```json\s*\n(.*?)\n```", re.S)
_CODE_SPAN = re.compile(r"`([^`]+)`")


def find_workspace(start: Path) -> Path | None:
    """Nearest ancestor of `start` (inclusive) that has .claude/profiles/."""
    p = start if start.is_dir() else start.parent
    for d in (p, *p.parents):
        if (d / PROFILE_DIR).is_dir():
            return d
    return None


def profile_paths(start: Path, name: str) -> list[Path]:
    """All `<dir>/.claude/profiles/<name>.md` from the workspace down to `start`, outer first."""
    p = start if start.is_dir() else start.parent
    found = [d / PROFILE_DIR / f"{name}.md" for d in (p, *p.parents) if (d / PROFILE_DIR / f"{name}.md").is_file()]
    return list(reversed(found))


def sections(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    current = ""
    for line in text.splitlines():
        m = _HEADING.match(line)
        if m:
            current = m.group(1).strip().lower()
            out.setdefault(current, "")
            continue
        if current:
            out[current] += line + "\n"
    return out


def section(start: Path, name: str, heading: str) -> str:
    """The named section, innermost profile that defines it wins."""
    result = ""
    for path in profile_paths(start, name):
        s = sections(path.read_text(encoding="utf-8", errors="replace"))
        if heading.lower() in s:
            result = s[heading.lower()]
    return result


def json_config(start: Path, name: str) -> dict:
    """Shallow-merged dict from every ```json fence in the profile chain (inner overrides)."""
    merged: dict = {}
    for path in profile_paths(start, name):
        for block in _FENCE.findall(path.read_text(encoding="utf-8", errors="replace")):
            try:
                data = json.loads(block)
            except json.JSONDecodeError:
                continue
            if isinstance(data, dict):
                merged.update(data)
    return merged


def repos_config(start: Path) -> ReposConfig:
    """The validated repos.md json fence. A fence with wrong types is reported and defaults apply."""
    try:
        return ReposConfig.model_validate(json_config(start, "repos"))
    except ValidationError as error:
        print(f"repos.md json fence ignored ({summarise(error)})", file=sys.stderr)
        return ReposConfig()


_REGEX_LIKE = re.compile(r"\\[dws]|\[|\(")


def ticket_id_patterns(start: Path) -> list[re.Pattern]:
    """Compiled regexes from backticks under `## Ticket id pattern` in tracker.md.

    Only spans that look like a regex (an escape such as \\d, a class, or a group) count;
    plain words in backticks in the same section are prose.
    """
    body = section(start, "tracker", "Ticket id pattern")
    patterns = []
    for span in _CODE_SPAN.findall(body):
        if not _REGEX_LIKE.search(span):
            continue
        try:
            patterns.append(re.compile(rf"\b(?:{span})\b"))
        except re.error:
            continue
    return patterns


def repo_aliases(repo_root: Path, workspace: Path | None) -> list[str]:
    """Names a repos.md json fence may use for this checkout: workspace-relative path,
    directory name, and the git remote's repository name (so worktrees match too)."""
    aliases = []
    if workspace:
        try:
            aliases.append(str(repo_root.resolve().relative_to(workspace.resolve())))
        except ValueError:
            pass
    aliases.append(repo_root.name)
    try:
        import subprocess
        url = subprocess.run(["git", "-C", str(repo_root), "remote", "get-url", "origin"],
                             capture_output=True, text=True, timeout=5).stdout.strip()
        name = re.sub(r"\.git$", "", url.rstrip("/").split("/")[-1].split(":")[-1])
        if name:
            aliases.append(name)
    except (OSError, subprocess.SubprocessError):
        pass
    return aliases


def required_checks(start: Path, repo_root: Path) -> list[str]:
    """Required CI check names for `repo_root` from repos.md's json fence.

    Fence shape: {"required_checks": {"<repo path from workspace root | dir name | remote repo name>": [...]}}
    """
    ws = find_workspace(start)
    if not ws:
        return []
    cfg = repos_config(start).required_checks
    for alias in repo_aliases(repo_root, ws):
        if alias in cfg:
            return list(cfg[alias])
    for key, names in cfg.items():
        if key.rstrip("/").split("/")[-1] in repo_aliases(repo_root, ws):
            return list(names)
    return []


_PATCH_FILE = re.compile(r"^\*\*\* (?:Update|Add) File: (.+?)\s*$", re.M)
_PATCH_MOVE = re.compile(r"^\*\*\* Move to: (.+?)\s*$", re.M)


def edited_paths(payload: HookPayload) -> list[Path]:
    """Files touched by an edit tool call, for both hosts.

    Claude Code (Edit|Write) sends `tool_input.file_path`. Codex (`apply_patch`, matched by the
    same `Edit|Write` matcher) sends the whole patch in `tool_input.command` (or `patch`), with
    `*** Update File:` / `*** Add File:` / `*** Move to:` lines relative to the session cwd.
    """
    cwd = payload.working_dir
    raw = payload.input_text("file_path")
    if raw:
        path = Path(raw)
        return [path if path.is_absolute() else cwd / path]
    text = payload.input_text("patch") or payload.input_text("command")
    if "*** Begin Patch" not in text:
        return []
    out: list[Path] = []
    for m in (*_PATCH_FILE.finditer(text), *_PATCH_MOVE.finditer(text)):
        path = Path(m.group(1).strip())
        path = path if path.is_absolute() else cwd / path
        if path not in out:
            out.append(path)
    return out
