# Agent skills

Agent Skills and shared hooks for a ticket-driven engineering workflow, usable from Claude Code
and Codex. The skills are project-agnostic: everything specific to a project (tracker ids,
repositories, how the real stack runs, brand) lives in that project's own
`.claude/profiles/*.md`, read on demand. See `_shared/profiles.md`.

## Install

```bash
git clone https://github.com/good-vibes-consultation/agent-skills.git
```

```bash
./agent-skills/install.sh
```

The installer:

- links every skill and `_shared/` into `~/.claude/skills` and `~/.agents/skills`;
- writes the shared hook commands into `~/.claude/settings.json` and `~/.codex/hooks.json`,
  pointing at wherever this repository was cloned, and leaves every other setting alone;
- keeps a `.bak` copy of each config file it rewrites;
- can be re-run after a pull or after moving the clone.

`./install.sh --dry-run` prints the links and the resulting hook config without changing anything.
It needs `bash` and [uv](https://docs.astral.sh/uv/). uv supplies Python and the locked dependencies (`pyproject.toml`, `uv.lock`) in `.venv` inside the clone, and every hook runs through `uv run`, so the machine's own Python is never used. Data that comes from outside the repository (the hook payload a host sends, the hook list, the json fence in a workspace's `repos.md`) is validated with pydantic models in `_shared/hooks/hook_models.py` and `_shared/install/merge_hooks.py`.

After pulling a change to the hook list or the dependencies, run `./install.sh` again. Run the tests with `uv run pytest`.

## Skills

| Skill | Use |
|---|---|
| `create-ticket` | Write or groom a ticket with Gherkin acceptance criteria and relations |
| `complete-ticket` | Implement a groomed ticket through to a verified pull request |
| `create-code` | Coding standards applied while implementing |
| `pr-review` | Review a branch and open the pull request |
| `e2e-playwright` | Run end-to-end checks on a real stack and publish the test report |
| `ui-design`, `ui-validator` | Build and verify UI against the project's brand profile |
| `ticket-matrix` | One page listing every ticket a session touched, in step with its PR |
| `create-adr`, `prd-creation`, `implement-prd` | Decision records and product requirement documents |
| `compliance-check` | Security and compliance audit of changed code |
| `no-ticket-refs` | Keep ticket ids out of source |
| `publish-release`, `rollback-release` | Promote a release to production, and back one out |

## Hooks

`_shared/hooks/hooks.spec.json` lists which script runs on which event for each host. The
scripts exit 0 outside a workspace that has `.claude/profiles/`.

| Script | Event | Does |
|---|---|---|
| `validate-code.py` | after an edit | lints the changed file |
| `check-ticket-refs.py` | after an edit | blocks ticket ids in source |
| `claude-md-budget.py` | after an edit | keeps instruction files within their size budget |
| `verify-ci.py` | after a shell command | checks CI after a commit or push |
| `video-pace-guard.py` | before a shell command | sends recorded Playwright runs through `record.sh` |
| `ticket-matrix-guard.py` | around an artifact publish | one ticket matrix per conversation |
| `artifact-lightbox.py` | before an artifact publish | adds the media viewer to pages with images or video |
| `stop-guard.py` | on stop | end-of-turn checks |

## Layout

```
<skill>/SKILL.md          one folder per skill, with its references/ and scripts/
_shared/hooks/            hook scripts and hooks.spec.json
_shared/install/          installer helpers
_shared/playwright/       human-paced Playwright recorder
_shared/profiles.md       how skills resolve a project's profiles
_shared/hosts.md          Claude Code and Codex differences
```
