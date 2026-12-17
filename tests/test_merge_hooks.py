import json
from pathlib import Path

import pytest
from merge_hooks import Spec, load_spec, merge, owned_scripts
from pydantic import ValidationError

HOOKS_DIR = Path(__file__).resolve().parent.parent / "_shared" / "hooks"


def test_shipped_spec_is_valid_and_every_script_exists():
    spec = load_spec(HOOKS_DIR / "hooks.spec.json")
    assert set(spec.root) == {"claude", "codex"}
    assert all((HOOKS_DIR / name).is_file() for name in owned_scripts(spec))


@pytest.mark.parametrize(
    "hook", [{"script": "a.py", "statusMesage": "typo"}, {"script": "../a.py"}, {"script": "a.py", "timeout": 0}, {}]
)
def test_bad_spec_is_rejected(hook):
    with pytest.raises(ValidationError):
        Spec.model_validate({"claude": {"Stop": [{"matcher": "", "hooks": [hook]}]}})


def test_merge_keeps_foreign_hooks_replaces_old_form_and_is_stable():
    spec = Spec.model_validate({"claude": {"Stop": [{"hooks": [{"script": "stop-guard.py", "timeout": 10}]}]}})
    config = {
        "permissions": {"allow": ["Bash(ls)"]},
        "hooks": {
            "Stop": [
                {
                    "matcher": "",
                    "hooks": [
                        {"type": "command", "command": "python3 /old/place/_shared/hooks/stop-guard.py"},
                        {"type": "command", "command": "echo mine"},
                    ],
                }
            ]
        },
    }
    hooks_dir = Path("/opt/my skills/_shared/hooks")
    once = merge(config, spec.root["claude"], owned_scripts(spec), hooks_dir, "/usr/local/bin/uv")
    commands = [h["command"] for g in once["hooks"]["Stop"] for h in g["hooks"]]
    assert commands == [
        "echo mine",
        "/usr/local/bin/uv run --frozen --no-dev --project '/opt/my skills' python '/opt/my skills/_shared/hooks/stop-guard.py'",
    ]
    assert once["permissions"] == config["permissions"]
    assert once["hooks"]["Stop"][1]["hooks"][0]["timeout"] == 10
    twice = merge(once, spec.root["claude"], owned_scripts(spec), hooks_dir, "/usr/local/bin/uv")
    assert json.dumps(twice) == json.dumps(once)
