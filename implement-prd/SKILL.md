---
name: implement-prd
description: Implement a feature from a PRD document. Use when the user provides a Notion URL, pasted PRD text, or says "implement this PRD / build from the PRD". Works across any full-stack web project.
tools: Read, Edit, Write, Bash, Agent
---


> Host notes (Claude Code vs Codex tool names, artifact and scratchpad fallbacks): `<skills root>/_shared/hosts.md`.

# Implement PRD

Implement a feature end-to-end from a Product Requirements Document.

The user provides a PRD — either as a Notion URL, a pasted document, or a reference to an existing file. They may also specify which layer(s) are in scope (backend only, frontend only, or both).

## Phase 1: Ingest the PRD

If a Notion URL is given, fetch it via MCP. If text is pasted, parse it directly. Extract:
- **Feature name** — used for branch and module naming
- **User stories / acceptance criteria** — the definition of done
- **Technical requirements** — API shape, data model changes, service dependencies
- **Out of scope** — explicit exclusions to avoid over-building
- **Open questions** — flag any ambiguities before coding; ask the user to resolve blockers

## Phase 2: Understand the stack

Before planning, orient yourself:
```bash
ls package.json pyproject.toml Cargo.toml go.mod 2>/dev/null   # detect language/runtime
cat package.json 2>/dev/null | head -40                          # detect framework
ls CLAUDE.md .claude/CLAUDE.md 2>/dev/null && cat CLAUDE.md     # project conventions
```

Note the framework, folder structure, and any project-specific conventions before proceeding.

## Phase 3: Plan

Produce a concise implementation plan:
1. List the files/modules that will be created or modified
2. Identify data model changes (migrations, schema updates)
3. Map user stories to backend service methods and frontend pages/components
4. Note any external service touchpoints (payments, auth, queues, etc.)
5. Estimate scope (small / medium / large) — confirm with user before proceeding if large

Keep the plan to a short bulleted list — no prose.

## Phase 4: Branch

```bash
git checkout -b feature/<kebab-case-feature-name>
```

If already in a worktree, skip this step.

## Phase 5: Implement — Backend

Follow the project's existing conventions (check CLAUDE.md and existing module structure first):
- Mirror the folder/module structure already established in the project
- Use the project's existing data access layer (ORM, query builder, raw SQL — match what's there)
- Validate inputs at the boundary (DTOs, schemas, or middleware — match project style)
- Services/handlers own business logic; keep controllers/routes thin
- Add a smoke-test endpoint or health check per new route group
- Wrap external calls (APIs, queues, databases) in error handling

## Phase 6: Implement — Frontend

Follow the project's existing conventions:
- Match the existing routing pattern (file-based, config-based, etc.)
- Reuse existing component primitives and design tokens — don't introduce new color values or spacing scales
- Responsive by default
- Check `CLAUDE.md` or a brand guide in `.claude/` for color/design constraints before writing any styles

## Phase 7: Lint & Type-check

```bash
# Run whatever lint/typecheck commands the project uses
# Check package.json scripts or CLAUDE.md for the right commands
npm run lint && npm run typecheck 2>/dev/null || \
npm run lint && npx tsc --noEmit 2>/dev/null || \
echo "Check CLAUDE.md for lint commands"
```

Fix all errors before reporting done.

## Phase 8: Report

Summarise:
- What was built (bullet per user story → done/partial/skipped)
- Files created/modified
- **Screenshots** — every user story that changes what an operator sees ships a screenshot of the
  final rendered state, shown here in the conversation as well as on the PR. Capture it after the
  page has settled (data loaded, gates resolved), not mid-load; a visual regression fix needs
  before *and* after; and name what it was run against — live stack or fixtures — plus anything
  stubbed or overridden to get the shot, since that is usually a finding of its own
- Any open questions or follow-up tasks
- How to manually test (key URLs and actions)

Before calling a story done, check that its verification would have failed without the change —
a test or manual check that also passes against the unfixed code has established nothing.
