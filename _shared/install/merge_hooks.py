#!/usr/bin/env python3
"""
Write the shared hooks into a host's hook config without touching anything else in it.

    merge_hooks.py --host claude|codex --config <path> --hooks-dir <abs dir> [--dry-run]

The hook list comes from `_shared/hooks/hooks.spec.json`. Every entry this installer owns is
recognised by its script name under a `_shared/hooks/` path, so a re-run replaces its own
entries and leaves hooks added by the user or by other tools where they are.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

OWNED_MARKER = "/_shared/hooks/"
CODEX_DESCRIPTION = (
    "Shared harness hooks (same scripts Claude Code runs from ~/.claude/settings.json). "
    "Trust them once with /hooks."
)


def load_json(path: Path) -> dict:
    if not path.is_file():
        return {}
    text = path.read_text(encoding="utf-8").strip()
    return json.loads(text) if text else {}


def owned_scripts(spec: dict) -> set[str]:
    return {
        hook["script"]
        for host in spec.values()
        for groups in host.values()
        for group in groups
        for hook in group["hooks"]
    }


def is_owned(command: str, scripts: set[str]) -> bool:
    return OWNED_MARKER in command and any(command.rstrip().endswith(f"/{name}") for name in scripts)


def without_owned(groups: list[dict], scripts: set[str]) -> list[dict]:
    kept = []
    for group in groups:
        hooks = [h for h in group.get("hooks", []) if not is_owned(h.get("command", ""), scripts)]
        if hooks:
            kept.append({**group, "hooks": hooks})
    return kept


def rendered(groups: list[dict], hooks_dir: Path) -> list[dict]:
    out = []
    for group in groups:
        hooks = []
        for hook in group["hooks"]:
            entry = {"type": "command", "command": f"python3 {hooks_dir / hook['script']}"}
            entry.update({k: v for k, v in hook.items() if k != "script"})
            hooks.append(entry)
        out.append({**{k: v for k, v in group.items() if k != "hooks"}, "hooks": hooks})
    return out


def merge(config: dict, host_spec: dict, scripts: set[str], hooks_dir: Path) -> dict:
    merged = dict(config)
    existing = dict(merged.get("hooks") or {})
    for event in set(existing) | set(host_spec):
        groups = without_owned(existing.get(event, []), scripts) + rendered(host_spec.get(event, []), hooks_dir)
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
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    spec = json.loads((args.hooks_dir / "hooks.spec.json").read_text(encoding="utf-8"))
    missing = sorted(name for name in owned_scripts(spec) if not (args.hooks_dir / name).is_file())
    if missing:
        print(f"merge_hooks: missing hook scripts in {args.hooks_dir}: {', '.join(missing)}", file=sys.stderr)
        return 1

    config = load_json(args.config)
    if args.host == "codex":
        config.setdefault("description", CODEX_DESCRIPTION)
    merged = merge(config, spec[args.host], owned_scripts(spec), args.hooks_dir)
    text = json.dumps(merged, indent=2, ensure_ascii=False) + "\n"

    if args.dry_run:
        sys.stdout.write(text)
        return 0
    args.config.parent.mkdir(parents=True, exist_ok=True)
    if args.config.is_file():
        backup = args.config.with_name(args.config.name + ".bak")
        backup.write_text(args.config.read_text(encoding="utf-8"), encoding="utf-8")
    args.config.write_text(text, encoding="utf-8")
    count = sum(len(g["hooks"]) for groups in spec[args.host].values() for g in groups)
    print(f"merge_hooks: {args.host}: {count} hook commands written to {args.config}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
