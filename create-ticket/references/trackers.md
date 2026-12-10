# Tracker adapters

How each tracker maps onto the ticket shape in SKILL.md. The workspace's
`.claude/profiles/tracker.md` overrides these with exact property names and allowed values.

Tool names for MCP connectors vary by install. Find the right ones with `ToolSearch`
(e.g. query `notion create`, `jira issue`, `linear issue`) rather than assuming a name.
If the connector needs authentication, tell the user to authorise it in their connector
settings — do not ask for tokens.

---

## Notion

**Tools:** Notion MCP — `notion-search`, `notion-fetch`, `notion-create-pages`, `notion-update-page`.

- **Target:** a database (data source). Fetch it once with `notion-fetch` to read its schema —
  property names, types, and select/status options — and use those exact names and values.
- **Title / Summary / Type / Priority / Estimate:** map to the database's matching properties.
- **Body:** Notion-flavoured Markdown in the page content. Gherkin goes in a ```gherkin block.
- **Epic:** usually a relation property (not the page parent) — set it to `["<page url>"]`.
- **Parent ticket:** a self-relation property if the database has one.
- **Blockers:** a two-way relation pair (`Blocked by` ↔ `Is blocking`). Set only the dependent
  side; the inverse fills automatically.
- **Never set:** `auto_increment_id` / unique-ID properties, created/edited metadata.
- **Duplicate search:** `notion-search` scoped to the database's `collection://<id>`.

## Jira

**Tools:** Atlassian/Jira MCP if connected (search with `ToolSearch` query `jira`); otherwise
`acli jira` if installed. No connector → produce Markdown for the user to paste.

- **Target:** project key + issue type (`Story`, `Bug`, `Task`, `Spike`/`Task`). Ask which
  project if not known.
- **Summary:** the title. **Description:** the body (ADF or wiki markup depending on the API;
  the MCP usually accepts Markdown). Gherkin goes in a `{code:gherkin}` / fenced block.
- **Acceptance criteria:** if the project has a dedicated AC custom field, put the Gherkin
  there *and* keep it in the description.
- **Priority, Story Points, Labels, Components:** use the project's configured values — read
  them from an existing issue or the create-meta endpoint rather than guessing.
- **Epic:** `parent` (next-gen / team-managed) or the Epic Link field (company-managed).
- **Blockers:** issue link type `Blocks` — create the link from blocker → dependent
  ("A blocks B"); Jira shows the inverse ("is blocked by") automatically.
- **Duplicate search:** JQL `project = KEY AND text ~ "<keywords>" AND statusCategory != Done`.

## Linear

**Tools:** Linear MCP (search with `ToolSearch` query `linear`).

- **Target:** team (+ optional project / cycle).
- **Title, Description (Markdown), Priority (0–4), Estimate, Labels, State:** direct fields.
- **Epic:** Linear `project`, or a parent issue for sub-issues.
- **Blockers:** issue relation `blocks` / `blocked by` — set once, inverse is automatic.
- **Duplicate search:** Linear issue search by keywords within the team.

## GitHub Issues

**Tools:** `gh` CLI.

```bash
gh issue create --repo <owner/repo> --title "<title>" --body-file <file> \
  --label <label> --milestone "<milestone>" --assignee <user>
gh issue list --repo <owner/repo> --search "<keywords> in:title,body state:open"
```

- **Type:** a label (`bug`, `enhancement`, `chore`, `spike`) — check `gh label list` for the
  repo's actual labels; don't create new ones without asking.
- **Epic:** a milestone, a tracking issue, or a sub-issue parent (`gh api` on the sub-issues
  endpoint) — use whichever the repo already uses.
- **Blockers:** GitHub has no universal blocker field. Use the repo's convention if it has one
  (issue dependencies via the API, or a `Blocked by #N` line + `blocked` label). State in the
  report which you used.
- **Priority / estimate:** labels or a Projects (v2) field if the repo uses a project board.
- Write the body to a file in the scratchpad and pass `--body-file` so Markdown isn't mangled
  by shell quoting.

## Anything else

If the user names a tracker not listed (Asana, ClickUp, Shortcut, Azure DevOps, Todoist, …):
1. `ToolSearch` for a connector by the tracker's name.
2. If found, fetch one existing ticket first to learn its fields, then map the SKILL.md shape
   onto them. Note which relations it can and can't express.
3. If not found, say so and produce the ticket(s) as Markdown to paste — ACs included.
