#!/usr/bin/env python3
"""
PreToolUse(Bash) hook (Claude Code and Codex) — a Playwright run that records video goes through
`_shared/playwright/record.sh`, so every action is paced like a person (1–2 s) and the video is reviewable.

Blocks (exit 2) a `playwright test` command that turns video on (`--video=…` other than off, or a
named spec file containing `recordVideo`, or PLAYWRIGHT_VIDEO on the command line) unless the human-pace preload is already in play
(record.sh on the command line, or NODE_OPTIONS carrying human-pace-preload). Everything else exits 0.
"""

import json
import re
import sys
from pathlib import Path

PRELOAD = "human-pace-preload"
RECORDER = "record.sh"


def records_video(command: str, cwd: Path) -> bool:
    if re.search(r"--video(?:=|\s+)(?!off\b)\S+", command) or re.search(r"PLAYWRIGHT_VIDEO=(?!off\b)\S+", command):
        return True
    for spec in re.findall(r"\S+\.spec\.[tj]s\b", command):
        path = Path(spec)
        path = path if path.is_absolute() else cwd / path
        try:
            if "recordVideo" in path.read_text(encoding="utf-8"):
                return True
        except (OSError, UnicodeDecodeError):
            continue
    return False


def main() -> int:
    try:
        data = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        return 0
    command = (data.get("tool_input") or {}).get("command") or ""
    if "playwright test" not in command and "playwright" not in command:
        return 0
    if RECORDER in command or PRELOAD in command:
        return 0
    cwd = Path(data.get("cwd") or ".")
    if not records_video(command, cwd):
        return 0
    sys.stderr.write(
        "video-pace-guard: this run records a video at machine speed. Record through "
        "`<skills root>/_shared/playwright/record.sh <same playwright args>` (forces the human-pace preload: "
        "1–2 s after every action, typing character by character) so the walkthrough is reviewable.\n"
    )
    return 2


if __name__ == "__main__":
    sys.exit(main())
