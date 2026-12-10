---
name: prd-creation
description: Create a structured PRD from a feature spike, exploration notes, or informal description. Use when the user says "write a PRD for X", "turn this spike into a PRD", or "document this feature". Outputs a complete PRD ready for Notion or file storage.
tools: Read, Write, Bash, Agent
---


> Host notes (Claude Code vs Codex tool names, artifact and scratchpad fallbacks): `<skills root>/_shared/hosts.md`.

# PRD Creation

Turn a technical spike, exploration session, or informal feature description into a structured, actionable PRD.

The user provides one of:
- Raw spike notes or exploration findings
- A session ID or summary to reference
- An informal description ("we want to do X for Y reason")
- An existing rough doc to polish

Ask any critical clarifying questions upfront (target users, success metric, deadline, affected services). Then produce the PRD.

## PRD Structure

Produce a markdown document with these sections in order:

### 1. Overview
- **Feature name** (kebab-case slug for branch/module naming)
- **Problem statement** — one paragraph: what pain, for whom, why now
- **Goal** — the single measurable outcome this feature achieves
- **Non-goals** — explicit exclusions (prevents scope creep)

### 2. Background
- Context, prior art, related features already built
- Key constraints (performance, compliance, external API limits)

### 3. User Stories
Format each as:
```
As a <role>, I want to <action> so that <outcome>.
  Acceptance criteria:
  - [ ] Criterion 1
  - [ ] Criterion 2
```
Order by priority (P0 = must ship, P1 = should ship, P2 = nice to have).

### 4. Technical Design
- **Data model** — new entities, fields, relations
- **API surface** — new endpoints (method, path, request/response shape)
- **Service dependencies** — external APIs, queues, third-party integrations
- **Frontend routes** — new pages or components
- **Sequence diagram** (text-based, optional) for complex flows

### 5. Out of Scope
Bullet list of things explicitly NOT covered by this PRD.

### 6. Open Questions
Unresolved decisions that block implementation. Tag each with an owner if known.

### 7. Success Metrics
How we know it shipped and works (measurable, time-bound where possible).

## Output

Write the PRD to `.claude/prds/<feature-slug>.md` and print the path.

If the user has Notion MCP available, offer to create the page in Notion — ask for the parent page ID.

Keep the PRD concise: a good PRD fits on 2–3 pages. Avoid padding.
