"""
Typed shapes for the data the shared hooks read from outside this repository.

  * HookPayload: the JSON a host (Claude Code or Codex) writes to a hook's stdin
  * ReposConfig: the ```json fence in a workspace's repos.md profile

Both hosts add fields over time, so unknown keys are ignored. A payload that does not match
is reported on stderr and the hook lets the action through: a guard never blocks on input it
cannot read.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, PositiveInt, ValidationError, field_validator


class HookPayload(BaseModel):
    model_config = ConfigDict(extra="ignore")

    hook_event_name: str = ""
    tool_name: str = ""
    tool_input: dict[str, Any] = Field(default_factory=dict)
    tool_response: Any = None
    cwd: str = ""
    session_id: str = ""
    transcript_path: str = ""
    stop_hook_active: bool = False

    @field_validator("hook_event_name", "tool_name", "cwd", "session_id", "transcript_path", mode="before")
    @classmethod
    def _null_is_empty(cls, value: Any) -> Any:
        return "" if value is None else value

    @field_validator("tool_input", mode="before")
    @classmethod
    def _null_is_no_input(cls, value: Any) -> Any:
        return {} if value is None else value

    @property
    def working_dir(self) -> Path:
        return Path(self.cwd or os.getcwd())

    def input_text(self, key: str) -> str:
        """A string field of tool_input, or "" when it is absent or not a string."""
        value = self.tool_input.get(key)
        return value if isinstance(value, str) else ""


def summarise(error: ValidationError) -> str:
    return "; ".join(f"{'.'.join(str(p) for p in e['loc']) or 'input'}: {e['msg']}" for e in error.errors()[:3])


def read_payload(hook: str) -> HookPayload | None:
    """The payload on stdin, or None (after one stderr line) when it is not a valid payload."""
    raw = sys.stdin.read()
    if not raw.strip():
        return None
    try:
        return HookPayload.model_validate_json(raw)
    except ValidationError as error:
        print(f"{hook}: unreadable hook payload, skipped ({summarise(error)})", file=sys.stderr)
        return None


class ReposConfig(BaseModel):
    """Keys of the repos.md json fence that hooks act on."""

    model_config = ConfigDict(extra="ignore")

    required_checks: dict[str, list[str]] = Field(default_factory=dict)
    claude_md_max_lines: PositiveInt = 200
