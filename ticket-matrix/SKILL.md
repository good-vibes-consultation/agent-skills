---
name: ticket-matrix
description: Maintain the Ticket Matrix, a published artifact listing every ticket created, groomed, scoped or worked in the session with its status, link, description, blockers, PR link and PR status, and keep each ticket's tracker status in step with its PR (opened → In Review, merged → Acceptance Testing, closed unmerged → ask the user). Runs automatically after create-ticket, complete-ticket and pr-review, after any gh pr create/ready/merge/close, and at the start of a session that has rows with open PRs. Use when the user says "ticket matrix", "what did we ticket this session", "sync ticket statuses", or "update the matrix".
tools: Read, Write, Edit, Bash, Artifact, AskUserQuestion, mcp__notion__notion-fetch, mcp__notion__notion-search, mcp__notion__notion-update-page
---


> Host notes (Claude Code vs Codex tool names, artifact and scratchpad fallbacks): `<skills root>/_shared/hosts.md`.

# Ticket Matrix

One artifact per session, titled **Ticket Matrix**, that answers "what tickets did this session touch and where is each one now". It is rebuilt from a JSON file by a script, so updating it costs one Bash call and one publish, never hand-written HTML.

## When this skill runs

| Trigger | What to do |
|---|---|
| `create-ticket` created or groomed a ticket | Add or refresh the row, then render + publish |
| `complete-ticket` or `pr-review` opened a PR | Set `pr`, `prStatus`, move ticket to **In Review**, render + publish |
| Any `gh pr ready / merge / close` in the session | Run **Sync** (below) |
| Session start in a workspace whose `matrix.json` has rows with an unresolved PR | Run **Sync** once, silently if nothing changed |
| User asks for the matrix | Render + publish, show the link |

A session that scopes tickets without creating them (a plan, a breakdown the user has not approved yet) still gets rows, with `status: "Scoped"` and no ticket link until the ticket exists.

## Data file

`<workspace>/.harness/tickets/matrix.json`. The workspace is the nearest ancestor of cwd that contains `.harness/`, else the nearest ancestor holding more than one git repo, else the git root. Create the directory on first use.

```json
{
  "sessions": {
    "2026-10-18-survey-email": { "sessionId": "<session uuid from the scratchpad path>", "artifactUrl": "https://claude.ai/artifact/…", "startedAt": "2026-10-18T14:02:00Z" }
  },
  "rows": [
    {
      "id": "ABC-1290",
      "title": "Require a recipient phone or email per channel",
      "url": "https://app.notion.com/p/…",
      "session": "2026-10-18-survey-email",
      "status": "In Review",
      "description": "Survey start is blocked until every recipient has contact details for each channel the survey uses.",
      "blockers": [ { "id": "ABC-1276", "url": "https://app.notion.com/p/…", "resolved": false } ],
      "pr": "https://github.com/example-org/api-service/pull/740",
      "prStatus": "Open",
      "needsDirection": false,
      "updatedAt": "2026-10-18T15:40:00Z"
    }
  ]
}
```

Field rules:
- `status` is the tracker's own value (`Backlog`, `Planned`, `In progress`, `In Review`, `Acceptance Testing`, `Accepted`, `Done`, `Archived`) or `Scoped` for a ticket that does not exist yet.
- `pr` and `prStatus` are **empty strings** while `status` is `Scoped`, `Backlog` or `Planned`.
- `prStatus` is one of `Draft`, `Open`, `Checks failing`, `Merged`, `Closed`, as returned by `scripts/pr-state.sh`.
- `description` is the ticket's one-sentence summary, at most 200 characters.
- The session key is `<YYYY-MM-DD>-<slug>`; pick the slug from the session's topic on first write and reuse it for the whole session.

## PR → ticket status rules

| PR event observed | Ticket status | Also |
|---|---|---|
| PR created (draft or ready) | **In Review** | Set `pr`, `prStatus`; link the PR on the ticket (body `## PR` section + `GitHub Pull Requests` relation if the synced page exists) |
| PR merged | **Acceptance Testing** | The user tests manually in a lower environment; do not move it further |
| PR closed without merge | **unchanged** | Set `prStatus: "Closed"`, `needsDirection: true`, and **ask the user** what to do (reopen, new branch, drop the ticket, leave it). Apply their answer, then clear the flag |
| PR reopened | **In Review** | Clear `needsDirection` |

Never move a ticket backwards from `Acceptance Testing`, `Accepted` or `Done` because of a PR event; report the mismatch instead.

## Sync procedure

Run this for every row whose `pr` is set and whose `prStatus` is not `Merged`:

```bash
SKILL=$(readlink -f ~/.claude/skills/ticket-matrix 2>/dev/null || readlink -f ~/.agents/skills/ticket-matrix)
bash "$SKILL/scripts/pr-state.sh" "<pr url>"      # prints: Draft | Open | Checks failing | Merged | Closed
```

For each row whose printed state differs from `prStatus`: update the row, apply the status rule above to the tracker (`notion-update-page`, `update_properties`, `{"Status": "<value>"}`), confirm the update succeeded, and set `updatedAt`. If a Notion call fails, keep the row's new `prStatus`, say which ticket could not be updated, and ask the user to do it by hand. Then render + publish.

## One matrix per conversation (hard rule)

A conversation owns exactly one Ticket Matrix artifact, created on its first publish and
updated in place for the rest of the conversation. Never a second one, never a differently
named one (`ticket-matrix-<topic>.html` is a second one), and never a republish of another
conversation's matrix.

- The conversation's identity is the session id in the scratchpad path
  (`…/<session-uuid>/scratchpad`). Store it as `sessions[<key>].sessionId`.
- Always render to the same path, `<scratchpad>/ticket-matrix.html`. Republishing that path
  keeps the URL; after compaction or resume, pass `sessions[<key>].artifactUrl` as `url`.
- A row that belongs to an earlier session and changes now (its PR merged, say) is updated in
  `matrix.json` and in the tracker only. It shows up in **this** conversation's matrix under
  "carried from earlier sessions"; the earlier conversation's artifact is left alone.
- An audit, a plan or a breakdown does not get its own artifact; its tickets are rows in the
  conversation's one matrix.
- Enforced by the `ticket-matrix-guard.py` hook: a second publish in the same conversation is
  rewritten into an update of the first, and a publish aimed at another conversation's matrix
  is refused.

## Render + publish

```bash
SKILL=$(readlink -f ~/.claude/skills/ticket-matrix 2>/dev/null || readlink -f ~/.agents/skills/ticket-matrix)
node "$SKILL/scripts/render.mjs" "<workspace>/.harness/tickets/matrix.json" "<session key>" > "<scratchpad>/ticket-matrix.html"
```

Publish `<scratchpad>/ticket-matrix.html` with the Artifact tool: first time with
`icon: "table"` and description "Tickets created, scoped or worked in this session, with PR
state"; every later time with the same path (and `url` = `sessions[<key>].artifactUrl` when the
scratchpad may have changed). Record the URL in `sessions[<key>].artifactUrl` right after the
first publish.

After publishing, show the link and the ledger in the conversation:

```
Ticket Matrix: <artifact url>
| Ticket | Status | PR | PR status |
| ABC-1290 Require a recipient phone… | In Review | #740 | Open |
```

## Tracker profile

The tracker, its ids and the exact status names for `review` and `acceptance` come from the
workspace `tracker.md` profile (`## Statuses`), resolved per
`<skills root>/_shared/profiles.md`. Without a profile, ask which tracker and which two
statuses to use, and name the mapping in the matrix header.

## What this skill never does

- Change a ticket's status for any reason other than the PR rules above.
- Close, merge or reopen a PR.
- Invent a row for a ticket the session did not create, groom, scope or work.
