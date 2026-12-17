# Workspace and repository profiles

Skills are global and project-agnostic. Everything a skill needs to know about *this* project
(which tracker, which repos and branches, how to verify, which brand) lives in small profile
files next to the code, resolved **workspace first, then repository**. Skills read the profile
they need on demand; CLAUDE.md only points at them.

## Where profiles live

```
<workspace>/.claude/profiles/tracker.md        tracker kind, ids, property names, status names, quirks
<workspace>/.claude/profiles/repos.md          repos, base branches, PR title format, ticket-id pattern, gates
<workspace>/.claude/profiles/verification.md   how to run the real stack, ports, auth seeding, verifiers, traps
<workspace>/.claude/profiles/brand.md          palette, typography, usage rules (UI skills)
<workspace>/.claude/profiles/rollback.md       approvers, deployables per layer, re-run rules, config, release comms (rollback-release)
<workspace>/.claude/profiles/releases.md       environments, promotion order, prod-only files, deploys, identity gates, release hub (publish-release)
<repo>/.claude/profiles/<same names>           optional overrides for one repository
```

A workspace is a directory that holds one or more git repositories and a `.claude/profiles/`
directory. A single repo that is its own workspace just puts the files at its root.

## How a skill resolves a profile

1. Start at cwd. Walk up. The first directory that contains `.claude/profiles/<name>.md` **and
   is a git repository root** is the repo profile. Keep walking; the first directory above it
   that contains `.claude/profiles/<name>.md` is the workspace profile.
2. Read the workspace profile, then the repo profile. A section heading present in both is
   taken from the repo profile; everything else comes from the workspace.
3. If neither exists, say so once, fall back to the skill's generic behaviour, and ask the user
   only for what cannot be inferred (for example, which tracker to use).

One-liner that prints the candidates, nearest last:

```bash
d=$(pwd); while [ "$d" != "/" ]; do [ -f "$d/.claude/profiles/$NAME.md" ] && echo "$d/.claude/profiles/$NAME.md"; d=$(dirname "$d"); done | tail -r
```

## Required sections per profile

**tracker.md** — `## Kind` (notion | jira | linear | github-issues | none), `## Identifiers`
(database / project ids, search scope), `## Properties` (exact field names and allowed values),
`## Statuses` (the tracker's names for: backlog, planned, doing, review, acceptance, done),
`## Ticket id pattern` (regex), `## ADRs` (where decision records live and the required
fields), `## Quirks` (API traps worth knowing).

**repos.md** — `## Repositories` (path, remote, language, role), `## Branches` (base branch
for feature PRs, protected branches), `## Pull requests` (title format, body headings that
must exist, who merges), `## Gates` (required checks by exact name, local commands for lint /
typecheck / unit / smoke), `## Conventions` (rules the code must follow that are not derivable
from the code, such as "no ticket ids in source").

**verification.md** — `## Backend stack` (how to bring the real backend up, readiness check,
traps), `## Frontend` (dev server command, port rules, env wiring), `## Auth seeding` (how to
drive the app as a logged-in user from automation), `## Verifiers` (existing scripts by
surface), `## Not available` (what cannot run locally and what to say in the report instead).

**brand.md** — palette with roles, hierarchy, usage rules, framework token mappings,
anti-patterns, contrast requirement.

**rollback.md** — `## Approvers` (who decides a rollback, hotfix branch shape), `## Environments`
(credentials profile, account, region, branch, hosts), `## Deployables` (per layer: names, how
traffic reaches them, how artifacts are named, plus the `live-state.sh` line), `## Deploy pipelines`
(workflows, dispatch and re-run rules, jobs that fire after a deploy), `## Config and secrets`,
`## Database` (migration tool, read-only ledger path per environment), `## Release communications`,
`## Health and signals` (endpoints, logs, post-rollback checks), `## Records`, `## Traps`.

**releases.md** — `## Environments and branches` (branch, hosts, GitHub Environments, promotion
branch names, which checks bind), `## Repos in promotion order` (and coupled pairs),
`## Production-only files and state keys` (`--infra` globs, expected values, state backend, plan
profile), `## Migrations`, `## Deploy workflows` (jobs that must be green, announce jobs, deploy
roles, Environment variable names), `## Identity gates`, `## Post-deploy checks`, `## Release hub`
(repo, workflows, draft lookup, scripts, marker blocks, broadcast), `## Release video and guide
renders`, `## Tracker` (release ticket flow, who merges and publishes).

## What the hooks read

The shared hooks in `_shared/hooks/` (registered once in `~/.claude/settings.json` for Claude Code
and once in `~/.codex/hooks.json` for Codex; host notes in `_shared/hosts.md`) find the workspace
by walking up from the edited file or the repo and exit silently when there is none:

| Hook | Event | Reads |
|---|---|---|
| `check-ticket-refs.py` | PostToolUse Edit\|Write (Codex: `apply_patch`, every file in the patch) | backticked regexes under `## Ticket id pattern` in `tracker.md` |
| `validate-code.py` | PostToolUse Edit\|Write | nothing from the profile; language by extension, repo root by `package.json` / `go.mod` |
| `verify-ci.py` | PostToolUse Bash (`git commit` / `git push`) | the ```json fence in `repos.md`: `{"required_checks": {"<repo path, dir name or remote repo name>": ["<check name>", …]}}` |
| `claude-md-budget.py` | PostToolUse Edit\|Write on CLAUDE.md / CLAUDE.local.md / AGENTS.md | `claude_md_max_lines` from the same fence (default 200); blocks an edit that leaves the file over budget without shrinking it |
| `ticket-matrix-guard.py` | PreToolUse + PostToolUse on `Artifact` | nothing from the profile; records the conversation's Ticket Matrix URL and rewrites any second matrix publish into an update of it |
| `video-pace-guard.py` | PreToolUse on `Bash` | nothing from the profile; refuses a `playwright test` that records video (config/`recordVideo`/`PLAYWRIGHT_VIDEO`) unless it runs through `_shared/playwright/record.sh`, which forces 1–2 s human pacing on every action |
| `artifact-lightbox.py` | PreToolUse on `Artifact` (publish) | nothing from the profile; appends `_shared/artifact-lightbox.html` to any page with images, video, inline svg or canvas so each asset opens in a modal gallery (prev/next across the page, image links included, full screen); replaces an older version of the snippet on republish |
| `stop-guard.py` | Stop | `required_checks` (blocks stopping on a ready PR with a red required check) and `claude_md_max_lines` (one learning nudge per session, pointing at memory rather than CLAUDE.md) |

Keep the json fence small and exact; it is the only part of a profile parsed by code.

## Writing a profile for a new workspace

Copy this file's section lists into the four files, fill in only what is true, and delete
sections that do not apply. A profile is pointers and exact values, never narrative or history.
Keep each under 120 lines. Add a `## Profiles` pointer to the workspace `CLAUDE.md` so a reader
knows they exist; do not paste their contents into CLAUDE.md.
