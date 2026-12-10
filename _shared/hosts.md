# Hosts: Claude Code and Codex

The skills in this folder are plain Agent Skills (`SKILL.md` with `name` + `description`,
scripts beside it). They load unchanged in both hosts:

| | Claude Code | Codex (CLI, ChatGPT desktop app, IDE) |
|---|---|---|
| Skills root | `~/.claude/skills/` | `~/.agents/skills/` (symlinks to the same folders) |
| Invoke by name | `/<skill>` or the Skill tool | `$<skill>` or `/skills` |
| Instruction file | `CLAUDE.md` (walks every parent dir) | `AGENTS.md` (`~/.codex/AGENTS.md`, then git root down to cwd; never above the git root) |
| Hooks | `~/.claude/settings.json` | `~/.codex/hooks.json` (trust once with `/hooks`) |
| Profiles | `<workspace>/.claude/profiles/*.md`, resolved per `_shared/profiles.md`, identical in both |

`<skills root>` in a skill means whichever of the two roots the host loaded it from; `_shared/`
is a sibling of every skill folder in both. Shared code lives there too: `_shared/playwright/record.sh`
(records every Playwright walkthrough at human pace, 1–2 s per action, via `human-pace-preload.cjs`)
is the same file in both hosts.

## Tool names a skill may mention, and what to do in the other host

| Skill says | Claude Code | Codex |
|---|---|---|
| Publish with the **Artifact** tool | claude.ai artifact, URL goes in the PR body | No artifact host. Write the same HTML to `<workspace>/.harness/reports/<YYYY-MM-DD>-<slug>/<name>.html`, embed images as `data:` URIs, link the file path in the PR body and tell the user where it is. Run `_shared/hooks/artifact-lightbox.py --inject <page>.html` so every asset opens full-size (Claude Code's hook does this automatically) |
| **SendUserFile** | sends the file | State the absolute path of the file |
| **AskUserQuestion** | structured question | Ask in plain chat and wait |
| **Agent** / subagent | background agent | Do the work inline, in order |
| **Skill** tool / `/name` | invoke | Read that skill's `SKILL.md` (`~/.agents/skills/<name>/SKILL.md`) and follow it, or `$name` |
| `mcp__notion__notion-*` | Notion MCP tool names | The same Notion MCP server under Codex's own tool naming; same operations |
| `<scratchpad>` | per-session scratch dir | `<workspace>/.harness/tmp/<YYYY-MM-DD>-<slug>/` (create it, do not commit it) |
| Session identity (Ticket Matrix) | session uuid in the scratchpad path | the `<YYYY-MM-DD>-<slug>` session key; matrix renders to `<workspace>/.harness/reports/<key>/ticket-matrix.html` |

The `tools:` line in a skill's frontmatter is a Claude Code hint; Codex ignores it.

## What is enforced only where a hook runs

The shared hooks (`_shared/hooks/`) run in both hosts: per-file lint, ticket-id check,
instruction-file budget, commit/push CI check, video-pace guard on Playwright runs, Stop guard. Codex delivers file edits as one
`apply_patch` call; the hooks read every file in the patch. The Ticket Matrix guard watches the
Artifact tool and therefore exists only in Claude Code; in Codex the one-matrix-per-conversation
rule is text, so follow it deliberately.
