"""
Write the shared hooks into a host's hook config without touching anything else in it.

    uv run merge_hooks.py --host claude|codex --config <path> --hooks-dir <abs dir> [--uv <path>] [--dry-run]

The hook list comes from `_shared/hooks/hooks.spec.json`. Every entry this installer owns is
recognised by its script name under a `_shared/hooks/` path, so a re-run replaces its own
entries and leaves hooks added by the user or by other tools where they are.

Each hook is written as `<uv> run --frozen --no-dev --project <repository> python <script>`, so it runs in
the repository's locked environment whatever interpreter the host machine has. The uv path is
absolute because a service's PATH often lacks the directory uv is installed in.
"""

from __future__ import annotations

import argparse
import json
import shlex
import shutil
import sys
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, PositiveInt, RootModel, ValidationError

OWNED_MARKER = "/_shared/hooks/"
CODEX_DESCRIPTION = (
    "Shared harness hooks (same scripts Claude Code runs from ~/.claude/settings.json). Trust them once with /hooks."
)


class HookSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    script: str = Field(pattern=r"^[A-Za-z0-9_.-]+\.py$")
    statusMessage: str | None = None
    timeout: PositiveInt | None = None


class GroupSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    matcher: str = ""
    hooks: list[HookSpec] = Field(min_length=1)


class Spec(RootModel[dict[str, dict[str, list[GroupSpec]]]]):
    """host name -> hook event -> matcher groups."""


def load_spec(path: Path) -> Spec:
    return Spec.model_validate_json(path.read_text(encoding="utf-8"))


def load_json(path: Path) -> dict:
    if not path.is_file():
        return {}
    text = path.read_text(encoding="utf-8").strip()
    return json.loads(text) if text else {}


def owned_scripts(spec: Spec) -> set[str]:
    groups = (group for host in spec.root.values() for groups in host.values() for group in groups)
    return {hook.script for group in groups for hook in group.hooks}


def is_owned(command: str, scripts: set[str]) -> bool:
    target = command.rstrip().rstrip("'\"")  # a path with a space is written quoted
    return OWNED_MARKER in command and any(target.endswith(f"/{name}") for name in scripts)


def without_owned(groups: list[dict], scripts: set[str]) -> list[dict]:
    kept = []
    for group in groups:
        hooks = [h for h in group.get("hooks", []) if not is_owned(h.get("command", ""), scripts)]
        if hooks:
            kept.append({**group, "hooks": hooks})
    return kept


def hook_command(uv: str, hooks_dir: Path, script: str) -> str:
    project = hooks_dir.parent.parent
    parts = (uv, "run", "--frozen", "--no-dev", "--project", str(project), "python", str(hooks_dir / script))
    return " ".join(shlex.quote(part) for part in parts)


def rendered(groups: list[GroupSpec], hooks_dir: Path, uv: str) -> list[dict]:
    out = []
    for group in groups:
        hooks = [
            {
                "type": "command",
                "command": hook_command(uv, hooks_dir, hook.script),
                **hook.model_dump(exclude={"script"}, exclude_none=True),
            }
            for hook in group.hooks
        ]
        out.append({"matcher": group.matcher, "hooks": hooks})
    return out


def merge(config: dict, host_spec: dict[str, list[GroupSpec]], scripts: set[str], hooks_dir: Path, uv: str) -> dict:
    merged = dict(config)
    existing = dict(merged.get("hooks") or {})
    for event in set(existing) | set(host_spec):
        groups = without_owned(existing.get(event, []), scripts) + rendered(host_spec.get(event, []), hooks_dir, uv)
        if groups:
            existing[event] = groups
        else:
            existing.pop(event, None)
    merged["hooks"] = existing
    return merged


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", choices=("claude", "codex"), required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--hooks-dir", type=Path, required=True)
    parser.add_argument("--uv", default=shutil.which("uv"), help="absolute path of uv (default: the one on PATH)")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    if not args.uv:
        print("merge_hooks: uv was not found on PATH; pass --uv <path>", file=sys.stderr)
        return 1
    try:
        spec = load_spec(args.hooks_dir / "hooks.spec.json")
    except ValidationError as error:
        print(f"merge_hooks: hooks.spec.json is not valid:\n{error}", file=sys.stderr)
        return 1
    if args.host not in spec.root:
        print(f"merge_hooks: hooks.spec.json has no entry for host '{args.host}'", file=sys.stderr)
        return 1
    missing = sorted(name for name in owned_scripts(spec) if not (args.hooks_dir / name).is_file())
    if missing:
        print(f"merge_hooks: missing hook scripts in {args.hooks_dir}: {', '.join(missing)}", file=sys.stderr)
        return 1

    config = load_json(args.config)
    if args.host == "codex":
        config.setdefault("description", CODEX_DESCRIPTION)
    merged = merge(config, spec.root[args.host], owned_scripts(spec), args.hooks_dir, args.uv)
    text = json.dumps(merged, indent=2, ensure_ascii=False) + "\n"

    if args.dry_run:
        sys.stdout.write(text)
        return 0
    args.config.parent.mkdir(parents=True, exist_ok=True)
    if args.config.is_file():
        backup = args.config.with_name(args.config.name + ".bak")
        backup.write_text(args.config.read_text(encoding="utf-8"), encoding="utf-8")
    args.config.write_text(text, encoding="utf-8")
    count = sum(len(g.hooks) for groups in spec.root[args.host].values() for g in groups)
    print(f"merge_hooks: {args.host}: {count} hook commands written to {args.config}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
