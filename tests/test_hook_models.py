import io
import json
from pathlib import Path

import pytest
from harness_profile import edited_paths, repos_config
from hook_models import HookPayload, ReposConfig, read_payload


def feed(monkeypatch, text: str) -> None:
    monkeypatch.setattr("sys.stdin", io.StringIO(text))


def test_payload_ignores_unknown_fields_and_nulls(monkeypatch):
    feed(monkeypatch, json.dumps({"tool_name": "Edit", "tool_input": None, "cwd": None, "new_host_field": 1}))
    payload = read_payload("t")
    assert payload is not None and payload.tool_input == {} and payload.cwd == ""


@pytest.mark.parametrize(
    "text", ["", "not json", "[1, 2]", json.dumps({"tool_input": "rm -rf"}), json.dumps({"session_id": 7})]
)
def test_unreadable_payload_is_skipped(monkeypatch, text):
    feed(monkeypatch, text)
    assert read_payload("t") is None


def test_unreadable_payload_is_reported(monkeypatch, capsys):
    feed(monkeypatch, json.dumps({"tool_input": "rm -rf"}))
    read_payload("my-hook")
    assert "my-hook: unreadable hook payload" in capsys.readouterr().err


def test_edited_paths_for_both_hosts():
    claude = HookPayload(tool_input={"file_path": "src/a.ts"}, cwd="/w")
    codex = HookPayload(tool_input={"command": "*** Begin Patch\n*** Update File: src/b.ts\n*** End Patch"}, cwd="/w")
    assert edited_paths(claude) == [Path("/w/src/a.ts")]
    assert edited_paths(codex) == [Path("/w/src/b.ts")]
    assert edited_paths(HookPayload(tool_input={"file_path": 5})) == []


def write_repos(tmp_path: Path, fence: dict) -> Path:
    profiles = tmp_path / ".claude" / "profiles"
    profiles.mkdir(parents=True)
    (profiles / "repos.md").write_text("# Repos\n\n```json\n" + json.dumps(fence) + "\n```\n")
    return tmp_path


def test_repos_config_reads_the_fence(tmp_path):
    ws = write_repos(tmp_path, {"claude_md_max_lines": 120, "required_checks": {"api": ["Lint"]}, "other": True})
    assert repos_config(ws) == ReposConfig(claude_md_max_lines=120, required_checks={"api": ["Lint"]})


@pytest.mark.parametrize(
    "fence", [{"claude_md_max_lines": "many"}, {"claude_md_max_lines": 0}, {"required_checks": ["Lint"]}]
)
def test_bad_fence_falls_back_to_defaults(tmp_path, capsys, fence):
    assert repos_config(write_repos(tmp_path, fence)) == ReposConfig()
    assert "repos.md json fence ignored" in capsys.readouterr().err
