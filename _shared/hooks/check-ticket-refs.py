#!/usr/bin/env python3
"""
PostToolUse(Edit|Write) hook (Claude Code; Codex apply_patch) — block tracker ticket ids in code.

The id patterns come from the workspace profile (`tracker.md`, `## Ticket id pattern`),
so the same hook serves every workspace. Outside a workspace, or for a workspace whose
tracker profile defines no pattern, it does nothing.

exit 0 — clean, not a code file, or no workspace
exit 2 — ticket ids found; stderr lists them and Claude removes them before continuing
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness_profile import edited_paths, find_workspace, ticket_id_patterns  # noqa: E402
from hook_models import read_payload  # noqa: E402

CODE_SUFFIXES = {
    ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs",
    ".go", ".tf", ".tfvars", ".py", ".rb", ".java", ".rs", ".kt", ".swift",
    ".sh", ".bash", ".zsh", ".yml", ".yaml",
}
EXCLUDE_SEGMENTS = {"node_modules", "dist", "build", ".terraform", ".git", ".next", "coverage", "vendor", ".claude"}


def check_one(path: Path) -> list[str]:
    if path.suffix.lower() not in CODE_SUFFIXES or EXCLUDE_SEGMENTS.intersection(path.parts) or not path.is_file():
        return []
    if find_workspace(path) is None:
        return []
    patterns = ticket_id_patterns(path)
    if not patterns:
        return []
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    hits = [(i, line.strip()) for i, line in enumerate(lines, 1) if any(p.search(line) for p in patterns)]
    if not hits:
        return []
    shown = ", ".join(p.pattern for p in patterns)
    msg = [
        f"Ticket id(s) found in code — remove before continuing: {path}",
        f"Workspace rule: no tracker ticket ids ({shown}) in source, comments or tests. Put the",
        "linkage in the ticket or the PR description instead. (ADR-NN references are fine.)",
        "",
    ]
    return msg + [f"  {path}:{ln}: {text}" for ln, text in hits[:20]]


def main() -> int:
    payload = read_payload("check-ticket-refs")
    if payload is None:
        return 0
    out = []
    for path in edited_paths(payload):
        out += check_one(path)
    if not out:
        return 0
    print("\n".join(out), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
