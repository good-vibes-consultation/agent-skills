---
name: no-ticket-refs
description: Convention — never put project-management ticket ids in source code, comments, tests or commit subjects. Use when writing or reviewing code, or when a comment is tempted to cite a ticket. Ticket linkage belongs in the tracker and the PR, not the code. The id pattern comes from the workspace profile.
---


> Host notes (Claude Code vs Codex tool names, artifact and scratchpad fallbacks): `<skills root>/_shared/hosts.md`.

# No ticket ids in code

**Rule:** source code, code comments, test names and commit subjects must not contain
project-management ticket ids. The code explains *what* and *why* on its own; the
*who-asked-for-it* linkage lives in the ticket and the PR description.

The id pattern is the `## Ticket id pattern` of the workspace `tracker.md` profile (for example
`ABC-\d+`, `PROJ-\d+`, `#\d+` for GitHub issues). Epic ids follow the same rule.

## Why
- Tickets are ephemeral and tool-specific; code outlives them.
- Reviewers should not need tracker access to understand a comment.
- The linkage already exists durably: PR body → ticket, and the tracker's PR relation.

## Allowed
- Architecture decision references (`ADR-NN`), which are durable design records.
- Plain technical rationale ("leftover forwardRef coupling, tracked separately").

## Do instead
- Keep the technical reason in the comment and drop the id.
- Put the ticket link in the PR description and on the ticket.
- A follow-up goes in the tracker, not in a `TODO(<id>)`.

## Enforcement
The shared PostToolUse hook `<skills root>/_shared/hooks/check-ticket-refs.py`
(registered in user settings) scans every edited code file inside a workspace for the profile's
patterns and blocks the edit until the id is removed. Outside a workspace it does nothing;
there, `pr-review` checks the diff for the pattern instead.

## Fixing a violation
```diff
- // proves the real ABC-811 handler logic, not just the shim relay
+ // proves the real websocket handler logic, not just the shim relay
```
