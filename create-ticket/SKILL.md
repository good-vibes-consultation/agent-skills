---
name: create-ticket
description: Create or groom well-formed development tickets in Notion, Jira, Linear, GitHub Issues, or whichever tracker the user names. Use when the user says "create a ticket", "make a ticket for X", "groom this ticket", "write up a task", "break this into tickets", or gives an informal task description that needs to become a proper ticket. Every ticket gets Gherkin acceptance criteria, passes a logical-coherence check, links its related resources, and has its relations (parent, epic, blockers) set. Implementation is owned by complete-ticket.
---


> Host notes (Claude Code vs Codex tool names, artifact and scratchpad fallbacks): `<skills root>/_shared/hosts.md`.

# Create Ticket

Turn an informal request into a ticket someone else could pick up and finish without
asking a single question. This skill owns ticket **quality**: clear scope, Gherkin acceptance
criteria, a coherent story from problem to done, linked resources, and correct relations.
Implementation is a separate concern (`/complete-ticket`), and it refuses tickets without ACs —
so a ticket this skill produces must always have them.

Two modes:
- **Create** — a new ticket (or a batch) from a description.
- **Groom** — an existing ticket (URL or ID) that is missing ACs, relations, or clarity. Fetch it,
  run the same steps, and update it in place rather than creating a duplicate.

---

## Non-negotiables

1. **Acceptance criteria, always.** No ticket is created or left groomed without Gherkin ACs.
2. **It must make sense.** Every ticket passes the coherence check in Step 5 before it is written.
3. **No duplicates.** Search the tracker first; groom an existing ticket instead of cloning it.
4. **No bare identifiers.** Every ADR, PRD, ticket, epic, or PR mentioned is a clickable link —
   `[ABC-843: Slim request bootstrap](https://…)`, never `ABC-843`.
5. **Relations are data, not prose.** A dependency written in the body is not a substitute for
   the tracker's blocker/parent relation.
6. **Confirm before writing.** Creating a ticket publishes it to a shared system. Show the user
   the drafted ticket(s) and get a yes before the first create/update call.

---

## Step 1: Pick the tracker

Resolve in this order, stopping at the first that applies:

1. **The user named one** ("in Jira", "as a GitHub issue", "in Linear") — use it.
2. **The user gave a ticket URL or ID** — the host tells you (`notion.so`/`app.notion.com`,
   `*.atlassian.net`, `linear.app`, `github.com/…/issues`).
3. **The workspace has a profile.** Resolve `tracker.md` per `<skills root>/_shared/profiles.md`
   (workspace `.claude/profiles/tracker.md`, overridden by the repo's). It names the tracker, the
   ids, exact property names, status names and quirks; use those values verbatim.
4. **Otherwise ask** which tracker, and which project/board/database inside it.

Then load `references/trackers.md` for that tracker's field mapping, relation support, and the
tool calls to use. If its tools aren't connected or authenticated, say so plainly and offer to
produce the ticket as Markdown for the user to paste — never silently switch trackers.

---

## Step 2: Understand the request

Pin down, from what the user said:

- **What** — the concrete change
- **Why** — the problem it solves or the value it delivers, for whom
- **Type** — `feature`, `bug`, `chore`, or `spike`
- **Scope** — one shippable unit of work (see sizing below)

For a **bug**, also capture: steps to reproduce, expected vs actual, environment, and evidence
(log line, screenshot, request id). A bug ticket without a reproduction is a spike.

For a **spike**, the deliverable is a decision or a document, time-boxed — its ACs describe the
questions answered, not code shipped.

If the problem, type, or scope is genuinely ambiguous, ask before drafting. A vague ticket is
worse than no ticket.

### Sizing

One ticket = one PR a reviewer can hold in their head. Split when any of these hold:
- ACs span more than one independently shippable behaviour
- It touches unrelated systems that could merge separately (e.g. schema migration vs UI)
- It would clearly exceed the tracker's top estimate (e.g. > 8 points)

When splitting, propose the breakdown and dependency order to the user first, then create as a
batch (Step 8).

---

## Step 3: Ground it in the codebase and existing work

Before writing, gather context so the ticket names real things:

- Read the project `CLAUDE.md` and orient to the affected area — name actual modules, routes,
  tables, or components rather than guessing.
- **Search the tracker** for tickets covering the same work (title keywords, key nouns). If one
  exists, switch to Groom mode on it.
- Collect related resources: ADRs that constrain the design, PRDs that specify behaviour, the
  parent epic, tickets this depends on, and tickets that depend on this. Resolve each to a URL.

---

## Step 4: Write Gherkin acceptance criteria

This is the definition of done.

```gherkin
Scenario: <short name>
  Given <precondition>
  When <action>
  Then <observable outcome>
  And <additional assertion>
```

Rules:
- **Happy path plus the failures that matter** — auth denied, empty state, invalid input,
  concurrency or retry where relevant. Typically 3–7 scenarios; more means it should be split.
- **Independently verifiable.** Each scenario can be checked on its own by someone who didn't
  write the code. No "works correctly", "is fast", "handles errors gracefully".
- **Observable behaviour over implementation** — "returns 403", "shows 'No results'", "row is
  written with status `failed`" — not "PaywallGuard throws".
- **Concrete values.** Name the role, the input, the limit, the message. Numbers beat adjectives
  ("within 2s", "max 2000 characters").
- **Bugs** get one scenario reproducing the defect (now passing) plus a regression guard.
- **Spikes** get scenarios like "Given the investigation is complete, Then a written
  recommendation exists covering X, Y, Z and is linked from this ticket".

---

## Step 5: Coherence check (the "does this make sense" gate)

Before showing the draft, check every item. Fix what fails; ask the user if you can't.

- [ ] **Title ↔ ACs.** The title describes what the ACs verify — nothing more, nothing less.
- [ ] **Problem ↔ ACs.** Every AC traces back to the stated problem; the problem is fully covered
      by the ACs (no requirement lives only in the context section).
- [ ] **No contradictions.** No two ACs demand incompatible outcomes; ACs don't contradict a
      linked ADR/PRD (if they must, say so explicitly and why).
- [ ] **Type fits.** A "bug" describes a deviation from intended behaviour; a "feature" adds
      behaviour; a "chore" has no user-visible change; a "spike" produces a decision.
- [ ] **Preconditions are reachable.** Every `Given` describes a state that exists or that a
      blocker ticket creates. If it depends on unbuilt work, that work is a `Blocked by`.
- [ ] **Scope is one unit.** Passes the sizing test in Step 2.
- [ ] **Out of scope is explicit** wherever a reader might reasonably assume more.
- [ ] **Dependencies are sane.** Blockers exist (or are in this batch), aren't already done, and
      form no cycle; nothing is blocked by itself.
- [ ] **A stranger could start.** Someone new to the ticket knows where to look and when they're
      done without asking.

---

## Step 6: Compose the ticket

Map onto the tracker's fields using `references/trackers.md` (and the project profile if one
applies — it overrides the generic mapping with exact property names and allowed values).

Body structure, adapted to the tracker's markup:

```markdown
## Context
<the problem, who it affects, and why now — link any motivating ADR/PRD>

## Acceptance Criteria
<Gherkin scenarios from Step 4>

## Technical notes            (optional — pointers, not a design)
<affected modules/files, known constraints, prior art>

## Related resources
- [ADR-XXX: <title>](<url>)
- [PRD: <name>](<url>)
- Blocked by [<ID>: <title>](<url>)

## Out of scope
<explicit non-goals>
```

Never set tracker-assigned fields (auto IDs, created-by, PR links) — those are assigned by the
tracker or by `/complete-ticket`.

---

## Step 7: Confirm with the user

Show the full draft — title, fields, body, relations — for each ticket (for a batch, a compact
table plus the dependency order). Refine until they say yes. Then write.

---

## Step 8: Create (or update) and wire relations

Use the tracker's create call from `references/trackers.md`.

**Relations are mandatory when they apply:** epic/project, parent ticket, and every real blocker.
Set only one side of a paired relation (the dependent ticket's "blocked by"), then read back the
blocker to confirm the inverse populated.

**Batch creation — two passes:**
1. Create every ticket first, setting epic/parent (those targets already exist).
2. Capture the returned IDs/URLs, then set the inter-ticket blocker relations. These updates are
   independent — issue them in parallel.

**Groom mode:** update the existing ticket in place. Preserve anything the user or team already
wrote that is still correct; replace, don't append, a stale AC section.

After writing, **read each ticket back** and confirm the ACs, fields, and relations actually
landed. A create call that succeeded but dropped a field is a common failure.

---

## Step 9: Report

```
✅ Ticket created: [<ID>: <title>](<url>)
   Tracker: <tracker> · Type: <type> · Priority: <priority> · Status: <status>
   Epic: [<epic>](<url>) (or none)
   Blocked by: [<ID>: <title>](<url>) (or none)

### Acceptance Criteria
Scenario: …
```

For a batch, one line per ticket in dependency order, then the ACs for each. Every resource is a
hyperlink. If anything couldn't be set (unsupported relation, missing permission), say exactly
what and how to fix it.

## Step 10: Ticket Matrix (always)

Every ticket this skill creates, grooms, or scopes-but-does-not-create gets a row in the session's
**Ticket Matrix** artifact. Run the `ticket-matrix` skill: add or refresh the rows (status, link,
one-sentence description, blockers; PR fields empty), render, publish, and show the link. This is
not optional and not conditional on the user asking for it.
