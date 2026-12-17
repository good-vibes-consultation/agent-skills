#!/usr/bin/env python3
"""
PostToolUse(Edit|Write) hook (Claude Code; Codex apply_patch) — per-file lint for the files just changed.

Language is taken from the file extension and the repository root from the nearest
package.json (TypeScript/JavaScript) or go.mod (Go) above the file. The hook only runs
inside a workspace that has `.claude/profiles/`; elsewhere it exits 0.

exit 0 — clean, not lintable, tool missing, or no workspace
exit 2 — lint errors; stderr is shown to Claude to fix before continuing
"""

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness_profile import edited_paths, find_workspace  # noqa: E402
from hook_models import read_payload  # noqa: E402

SKIP_FRAGMENTS = ["node_modules/", "/dist/", "/build/", "/coverage/", "/.next/", "/prisma/generated/",
                  "__generated__", ".pb.go", ".d.ts", "/proto/", "test.json", "/.claude/"]
TS_EXTENSIONS = {".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs"}
GO_EXTENSIONS = {".go"}
TIMEOUT = 30


def nearest(path: Path, marker: str) -> Path | None:
    for d in path.parents:
        if (d / marker).is_file():
            return d
    return None


def run(cmd: list, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, timeout=TIMEOUT)


def lint_typescript(file_path: Path, repo: Path) -> tuple[bool, str]:
    try:
        result = run(["npx", "--no", "eslint", str(file_path.relative_to(repo))], cwd=repo)
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return True, ""
    out = (result.stdout + result.stderr).strip()
    return (False, out) if result.returncode != 0 and out else (True, "")


def lint_go(file_path: Path, repo: Path) -> tuple[bool, str]:
    issues = []
    try:
        if run(["gofmt", "-l", str(file_path)], cwd=repo).stdout.strip():
            issues.append(f"gofmt: {file_path.name} is not formatted — run: gofmt -w {file_path}")
        result = run(["go", "vet", f"./{file_path.parent.relative_to(repo)}"], cwd=repo)
        out = (result.stdout + result.stderr).strip()
        if result.returncode != 0 and out:
            issues.append(f"go vet:\n{out}")
    except (subprocess.TimeoutExpired, FileNotFoundError, ValueError):
        pass
    return (False, "\n\n".join(issues)) if issues else (True, "")


def lint_one(path: Path) -> tuple[bool, str]:
    if not path.exists() or any(f in str(path) for f in SKIP_FRAGMENTS) or find_workspace(path) is None:
        return True, ""
    suffix = path.suffix.lower()
    if suffix in TS_EXTENSIONS:
        repo = nearest(path, "package.json")
        return lint_typescript(path, repo) if repo else (True, "")
    if suffix in GO_EXTENSIONS:
        repo = nearest(path, "go.mod")
        return lint_go(path, repo) if repo else (True, "")
    return True, ""


def main() -> None:
    data = read_payload("validate-code")
    if data is None:
        sys.exit(0)
    failures = []
    for path in edited_paths(data):
        passed, output = lint_one(path)
        if not passed:
            failures.append(f"Lint errors in {path} — fix before continuing:\n\n{output}")
    if failures:
        print("\n\n".join(failures), file=sys.stderr)
        sys.exit(2)
    sys.exit(0)


if __name__ == "__main__":
    main()
