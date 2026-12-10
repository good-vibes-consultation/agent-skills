---
name: create-adr
description: Create an Architecture Decision Record in the project's decision-record store (a Notion database, a Jira/Confluence space, or a docs/adr folder, as the workspace profile says). Use when the user says "create an ADR", "write an ADR", "document this decision", or "record this architecture decision".
tools: Read, Write, Bash, Agent, mcp__notion__notion-create-pages, mcp__notion__notion-fetch, mcp__notion__notion-search
---


> Host notes (Claude Code vs Codex tool names, artifact and scratchpad fallbacks): `<skills root>/_shared/hosts.md`.

# Create ADR

An ADR records one architecture decision with its context, alternatives and consequences, in
the place the project keeps them. The place and the required fields come from the workspace
profile; the structure and the bar for "done" do not change between projects.

## Step 0: Resolve where ADRs live

Read the `## ADRs` section of the `tracker.md` profile (resolution rules in
`skills/_shared/profiles.md`). It names the store and its required fields:

| Store | How to create | Numbering |
|---|---|---|
| Notion database | `notion-create-pages` with `parent.type: data_source_id`; property names and allowed values from the profile | auto-assigned; never set it |
| `docs/adr/` folder | `NNNN-<slug>.md`, next number from the folder | you assign |
| Confluence / other | the profile's tool; otherwise produce Markdown for the user to paste | per profile |

If no profile exists, ask where ADRs live before writing anything. If the store's connector is
unauthorised, say so first and stop at "needs authorisation"; a local draft is not the
deliverable unless the profile says the store is a folder.

## Step 1: Gather information

Required: title (short noun phrase), context, decision (one sentence), rationale, at least one
alternative with why it was rejected, consequences, status (`Proposed` unless the user says it
is settled). Optional: system/area, tags, links, related ADRs. Ask for missing required fields;
do not create a stub.

## Step 2: Write the body

```markdown
## <Title>
Date: <YYYY-MM-DD>

## Status
<Proposed | Draft | Accepted>

## Author
<user's name, or the team name from the profile>

## Context
<problem, constraints, why a decision is needed now>

## Decision
<what was chosen and how it will be applied>

## Alternatives
| Alternative | Pros | Cons |
|---|---|---|

## Rationale
<why the choice beats the alternatives, against the context>

## Consequences
<positive and negative outcomes, follow-up work, impacts>

## References
<links: PRDs, tickets, PRs, prior ADRs, all as hyperlinks>
```

Map the same fields onto the store's properties exactly as the profile names them. Related ADRs
must be real references in the same store (search by title if the user names them).

## Step 3: Create and report

Create it, then report the URL or path, the title, and the assigned number. Every reference in
the report is a hyperlink. Never create an ADR anywhere other than the profile's store.
