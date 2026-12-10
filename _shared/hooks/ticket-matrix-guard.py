#!/usr/bin/env python3
"""
Claude Code hook on the Artifact tool — one Ticket Matrix per conversation.

PreToolUse  (matcher "Artifact"): when the publish is a Ticket Matrix page (the file's
            <title> is "Ticket Matrix" or its name starts with ticket-matrix) and this
            conversation already published one, rewrite the call to update that artifact
            (`url` set, `icon` dropped). If the call tries to publish to a *different*
            matrix URL, block it: a conversation never republishes another conversation's
            matrix.
PostToolUse (matcher "Artifact"): record the URL the publish returned for this session.

State: ~/.claude/state/ticket-matrix/<session_id>.json  {"url": ..., "file_path": ...}
Non-matrix artifacts are never touched.
"""

import json
import os
import re
import sys
from pathlib import Path

STATE_DIR = Path(os.environ.get("CLAUDE_CONFIG_DIR", str(Path.home() / ".claude"))) / "state" / "ticket-matrix"
URL_RE = re.compile(r"https://claude\.ai/artifact/[A-Za-z0-9]+")
TITLE_RE = re.compile(r"<title>\s*Ticket Matrix\s*</title>", re.I)


def is_matrix_publish(tool_input: dict) -> bool:
    if tool_input.get("action") not in (None, "publish") or tool_input.get("asset"):
        return False
    fp = tool_input.get("file_path")
    if not fp:
        return False
    p = Path(fp)
    if p.name.lower().startswith("ticket-matrix"):
        return True
    try:
        with p.open(encoding="utf-8", errors="replace") as fh:
            return bool(TITLE_RE.search(fh.read(8192)))
    except OSError:
        return False


def state_path(session_id: str) -> Path:
    return STATE_DIR / f"{session_id}.json"


def load_state(session_id: str) -> dict:
    try:
        return json.loads(state_path(session_id).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def save_state(session_id: str, data: dict) -> None:
    try:
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        state_path(session_id).write_text(json.dumps(data), encoding="utf-8")
    except OSError:
        pass


def pre(data: dict) -> int:
    tool_input = data.get("tool_input") or {}
    session_id = str(data.get("session_id") or "")
    if not session_id or not is_matrix_publish(tool_input):
        return 0
    recorded = load_state(session_id).get("url")
    requested = tool_input.get("url")
    if recorded:
        if requested == recorded:
            return 0
        updated = dict(tool_input)
        updated["url"] = recorded
        updated.pop("icon", None)
        out = {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "allow",
                "updatedInput": updated,
            },
            "systemMessage": f"Ticket Matrix: this conversation already has one at {recorded}; the publish was "
                             "redirected to update it in place. One matrix per conversation.",
        }
        print(json.dumps(out))
        return 0
    if requested:
        print("Ticket Matrix: this conversation has no matrix yet, and a conversation never republishes another "
              f"conversation's matrix ({requested}). Publish the page without `url` to create this conversation's "
              "own matrix; rows from earlier sessions appear in it under 'carried from earlier sessions'.",
              file=sys.stderr)
        return 2
    return 0


def post(data: dict) -> int:
    tool_input = data.get("tool_input") or {}
    session_id = str(data.get("session_id") or "")
    if not session_id or not is_matrix_publish(tool_input):
        return 0
    resp = data.get("tool_response")
    text = resp if isinstance(resp, str) else json.dumps(resp)
    m = URL_RE.search(text or "")
    if not m:
        return 0
    state = load_state(session_id)
    if state.get("url") and state["url"] != m.group(0):
        print(f"Ticket Matrix: a second matrix ({m.group(0)}) was created in this conversation; the first is "
              f"{state['url']}. Keep using the first and delete the duplicate if it has no rows of its own.",
              file=sys.stderr)
        return 2
    save_state(session_id, {"url": m.group(0), "file_path": tool_input.get("file_path")})
    return 0


def main() -> int:
    try:
        data = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        return 0
    if data.get("tool_name") != "Artifact":
        return 0
    event = data.get("hook_event_name", "")
    if event == "PreToolUse":
        return pre(data)
    if event == "PostToolUse":
        return post(data)
    return 0


if __name__ == "__main__":
    sys.exit(main())
