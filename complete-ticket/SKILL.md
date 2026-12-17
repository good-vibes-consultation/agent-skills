---
name: complete-ticket
description: Implement an already-groomed development ticket end-to-end. Use when the user says "complete this ticket", "work on this ticket", "implement ticket X", or provides a Notion/Jira URL. Sets ticket to In Progress, plans, implements following clean architecture and 12-factor principles, verifies the feature live on the real stack named in the workspace verification profile (backend replica + frontend dev server), posts screenshots and a video on the PR, then sets the ticket to In Review. Expects acceptance criteria and relations to already exist — grooming is owned by create-ticket.
tools: Read, Edit, Write, Bash, Agent, Artifact, Skill, SendUserFile
---


> Host notes (Claude Code vs Codex tool names, artifact and scratchpad fallbacks): `<skills root>/_shared/hosts.md`.

# Complete Ticket

Work a development ticket from start to PR-ready, following clean architecture and 12-factor app principles.

The user provides a ticket — either as a Notion URL, Jira URL, ticket ID, or pasted ticket content.

---

## Resource linking rule (applies to everything this skill emits)

**Never refer to any resource by a bare identifier** in the plan, PR body, or final report. Every mention of an ADR, PRD, ticket, epic, or PR must be a clickable hyperlink.

| Instead of | Write |
|------------|-------|
| ADR-005 | [ADR-005: Monorepo architecture](https://app.notion.com/p/...) |
| ABC-843 | [ABC-843: Slim request bootstrap](https://app.notion.com/p/...) |
| BILLING-PRD | [Billing PRD](https://app.notion.com/p/...) |
| api-service PR #241 | [api-service#241](https://github.com/...) |

To resolve a URL: search the tracker and ADR store named in the workspace `tracker.md` profile,
the workspace for PRDs, or `gh pr view <num> --json url` for GitHub PRs.

---

## Step 0: Resolve the workspace profiles

Per `<skills root>/_shared/profiles.md`, read `tracker.md` (tracker, ids, property and status
names, ticket id pattern), `repos.md` (base branch, PR title and body rules, required checks,
gate commands, conventions) and `verification.md` (how the real stack runs). Every
tracker-specific name below (`In Progress`, `In Review`, property names) means the profile's
value for that role. Without a profile, ask which tracker and which repo before Step 2.

## Step 1: Fetch the ticket

Fetch the ticket through the tracker's tools (Notion MCP, Jira MCP, `gh issue view`, or pasted
content). Extract:
- Title, summary / description, and the **acceptance criteria**
- Status
- Blockers — resolve each to URL + title; a ticket with unresolved blockers should not be implemented yet — flag it to the user
- Parent ticket / epic — for context
- Any linked ADRs or PRDs mentioned in the body — these constrain the implementation, so read them

### This skill does not groom tickets

Ticket quality — writing acceptance criteria, setting relations, linking resources — is
owned by `/create-ticket`. If the ticket **has no acceptance criteria**, stop and tell the
user to groom it first (`/create-ticket` can do this). Do not invent ACs here and do not
mark a ticket complete without them.

---

## Step 2: Set status → In Progress

**Immediately** — before planning or coding — set the ticket's status to the profile's `doing`
value (Notion: update the status property; Jira: transition).

Confirm the update succeeded. If the MCP call fails, tell the user and ask them to update manually, then continue.

---

## Step 3: Plan the solution

### Understand the domain

```bash
# Read CLAUDE.md for project conventions
cat CLAUDE.md 2>/dev/null || cat .claude/CLAUDE.md 2>/dev/null

# Orient to the affected module(s)
# Find existing patterns to follow rather than invent new ones
```

### Solution design (output as a short doc)

- **What changes** — files to create or modify, new endpoints, schema changes
- **Architecture decisions** — which layer owns what logic (see Clean Architecture below)
- **External dependencies** — new env vars, third-party calls, queue interactions
- **Related resources** — link every ADR, PRD, or ticket referenced (use actual hyperlinks per the resource linking rule)
- **Acceptance criteria mapping** — each AC → the specific code change that satisfies it
- **Edge cases** — failure modes, empty states, auth boundaries

Present the plan to the user and get confirmation before writing any code.

---

## Step 4: Implement — apply the `create-code` skill

**All code written in this step must follow the `/create-code` skill rules.** That skill
is the authoritative source for syntax, naming, comment discipline, error handling,
testing conventions, and language-specific idioms (TypeScript/NestJS, Go, Next.js).

Key rules to carry into every file touched:

- **No comments unless the constraint rule is met** — code must be self-documenting;
  never reference tickets, conversations, or task IDs in comments or source
- No `any` types; no magic strings; no hardcoded config
- Services own logic; controllers are thin dispatchers; repositories own persistence
- Co-locate unit tests with every new file

### Clean Architecture layer boundaries

```
Request/Event
     ↓
Controllers / Route Handlers   ← validate input, call service, return response; zero logic
     ↓
Services / Use Cases           ← all business logic; no DB calls directly
     ↓
Domain / Entities              ← core rules; zero framework imports
     ↓
Repositories / Adapters        ← DB, external APIs, queues
```

### Layer checklist
- [ ] Controllers have zero business logic
- [ ] Services have zero direct persistence calls
- [ ] Domain entities have zero framework/ORM imports
- [ ] New external integrations are behind an interface
- [ ] Dependency injection throughout — no `new ConcreteService()` inside a service

---

## Step 5: Implement — 12-Factor App principles

| Factor | Rule |
|--------|------|
| **Config** | All config from env vars — no hardcoded URLs, credentials, or env names in source |
| **Backing services** | DBs, queues, caches swappable via env var, never hardwired |
| **Stateless processes** | No in-memory state that must survive a restart — use Redis/DB |
| **Logs** | Write to stdout/stderr only; no file logging; no silent swallows |
| **Dev/prod parity** | Only env vars differ between environments — no env-conditional logic |
| **Port binding** | Ports come from config, never hardcoded |

### 12-Factor checklist
- [ ] No hardcoded environment names in business logic
- [ ] No hardcoded URLs, ports, or credentials in source
- [ ] All new config in `.env.example` or equivalent
- [ ] No module-level caches or static state that breaks horizontal scaling
- [ ] Logs to stdout only

---

## Step 6: Code quality gates

After implementing, run all quality checks:

```bash
# Lint
npm run lint 2>&1 | tail -30

# Type check
npx tsc --noEmit 2>&1 | tail -30

# Unit tests for changed modules
npm test -- --testPathPattern="<changed-module>" 2>&1 | tail -30
```

Fix all failures before proceeding. Do not skip or suppress errors.

---

## Step 7: Self-review against acceptance criteria

Go through each Gherkin AC from the ticket one by one:

```
Given <precondition> / When <action> / Then <expected outcome>
  → Satisfied by: <specific file:line or behaviour>
  → Status: ✅ Done / ⚠️ Partial / ❌ Missing
```

If any AC is missing or partial, implement it before moving on.

---

## Step 8: PR readiness check

### Live verification — required for every feature, both halves

**No feature is done until it has been exercised on a real stack — the backend replica and the
frontend dev server named in the workspace `verification.md` profile.** Unit tests, a clean
typecheck, and a green CI run say the code compiles and its units behave — they do not say the
feature works. Run it before the PR exists.

| Half | Where it runs | What counts | What does not |
|------|---------------|-------------|---------------|
| Backend | **the real backend replica** (`## Backend stack` in `verification.md`) | A real request or event through the deployed-shaped path (gateway → function → DB/queue/cache), with real ids and before/after column values read back out of the replica DB; the existing verifier scripts for the surface you touched, run and quoted with counts | A service class called directly in a test harness; a mocked repository; "the unit test covers it" |
| Frontend | **the frontend dev server on the profile's port, pointed at the replica** (`## Frontend` in `verification.md`) | The running app driven as a real logged-in user, with every request in the network log going to the replica, console clean | A mocked API or MSW; Storybook; a screenshot of a component in isolation; a dev server that fell back to another port |

**The profile's port or nothing** — backend CORS allowlists are exact origins, so a dev server
on a fallback port is blocked and fails as a blank page rather than a legible error. Free the port.

The `e2e-playwright` skill (Step 2) owns the replica bring-up, the verifier list, the frontend
wiring, the session-seeding recipe, and the traps — follow it rather than improvising a stack.

If the replica genuinely cannot run, that is a `⬜ NOT COVERED` row with the reason, surfaced to
the user before the PR is opened — not a quiet downgrade to fixtures or a mocked API.

### Test report — required, and it gates Step 9

**No PR is opened or marked ready without a published test report.** The report is evidence of
what was actually verified — not a claim that tests pass. Produce it with the `e2e-playwright`
skill (Steps 6–7), which owns the format for every kind of run: unit, integration, e2e, and
live/manual runs against a real stack.

It must contain, in this order:

| Section | Requirement |
|---------|-------------|
| Verdict ledger | One row per objective (AC or behaviour), with a status chip — `✅ VERIFIED` / `⚠️ PARTIAL` / `❌ FAILED` / `⬜ NOT COVERED` — before any detail |
| What was run | Suite, the literal command (or manual action), real counts, result |
| Per-objective evidence | Real identifiers and real values — ids, SIDs, HTTP statuses, before/after column values. Never "works" or "as expected" |
| What failed / was not covered | Stated plainly, even on a green run. **A report that lists only successes is not a report** — name the coverage boundary |
| Verdict-vs-cause divergences | Where a run's overall verdict differs from what the change did (carrier misclassification, flaky third party, runner exhaustion), label it as such with the evidence and re-run — never report it as a plain pass or a plain fail |
| Pre-existing defects | Anything the testing surfaced that the change did not cause, reported separately, with the evidence it is pre-existing (diff analysis, repro on the base branch). Do not fix it in this PR |
| UI evidence | A screenshot of the final rendered state for every change an operator can see (see below). Omit the section only when nothing visual changed |
| What this does NOT establish | Environments, scale, tenants, and races not exercised |

Publish it as an **Artifact** and carry the URL into the PR body (Step 9). Every screenshot, video and chart on the page opens full-size: the `artifact-lightbox.py` hook appends `<skills root>/_shared/artifact-lightbox.html` (modal viewer with full screen, 1:1 zoom, prev/next) to any page with media before the publish. In Codex, run `python3 <skills root>/_shared/hooks/artifact-lightbox.py --inject <page>.html` yourself. If a live or e2e run
was not possible at all, say so in the ledger as `⬜ NOT COVERED` with the reason — do not omit
the report.

### A check that cannot fail proves nothing

Before any objective is marked `✅ VERIFIED`, confirm the check fails without the fix — revert the
change, or deliberately force the condition it depends on (a slow response, an empty cache, a
delayed entitlement read). A test that passes against the broken code too, because the race was
always won locally, has verified nothing; its status is `⚠️ PARTIAL` until it has been made to
fail. This applies to every objective, not just UI ones.

### Screenshots and video for anything an operator can see

**Every change that alters what an operator sees produces both screenshots and a video of the
flow** — captured on the replica, carried in the report, posted on the PR (Step 10), *and* shown
to the user in the conversation. A URL the user has to click through is not delivery.

- **Screenshot the settled state, not a mid-load frame.** Wait for the thing being demonstrated
  to resolve — the entitlement read, the fetch, the redirect. A frame captured too early shows
  the page in exactly the broken state the fix removed, and it will be read as proof of the bug.
- **A fix to a visual regression needs before *and* after.** One image of a correct-looking page
  does not show that anything changed.
- **Record a 20–60s video of the golden path** on the session's dev-server port over the replica API, from the entry
  point a real user starts at — not
  a deep link into the fixed component. A still cannot show a transition, a loading sequence, an
  optimistic update rolling back, a drag, a modal flow, or a redirect. A Playwright spec run
  through `<skills root>/_shared/playwright/record.sh` (`.webm`) is preferred because it re-runs; a `gif_creator`
  or screen recording is acceptable when no spec exists.
- **Every action in the video takes 1–2 seconds, like a person doing it.** `record.sh` enforces
  it on any spec (1–2 s after every action, typing character by character, video on for every
  context; the `video-pace-guard` hook refuses a bare `playwright test` that records); for a
  hand-driven recording wait 1–2 s between actions. A machine-speed recording is re-recorded.
- **Say what the media was taken against** — the frontend dev server over which backend, which role. A
  screenshot against stubbed data proves the component renders, not that the feature works.
- **Name anything that had to be stubbed or overridden** to make the shot possible — a plan gate,
  an entitlement, an auth session. State it alongside the image; it is usually a finding in its
  own right and belongs in the report, not just in your head.

### Readiness checklist

- [ ] Clean architecture boundaries respected (no layer violations)
- [ ] 12-factor rules followed (no hardcoded config, stateless, logs to stdout)
- [ ] No `any` types, no magic strings, no dead code
- [ ] All new env vars in `.env.example`
- [ ] Auth/access control on any new endpoints
- [ ] No secrets in source
- [ ] Lint and type-check pass
- [ ] All acceptance criteria met
- [ ] Test report written, published as an Artifact, and its URL in hand
- [ ] Every objective in the report ledger is `✅ VERIFIED`, or its `⚠️`/`❌`/`⬜` status is justified in the PR body
- [ ] Each `✅ VERIFIED` objective was confirmed to fail without the fix
- [ ] The feature was exercised live — backend on the replica, frontend on the session's port against it — and the ledger has a row for each
- [ ] Any operator-visible change has settled-state screenshots **and** a golden-path video in the report and on the PR — before *and* after for a visual regression — captioned with what it was run against and what was stubbed
- [ ] That same media was shown to the user in the conversation, not only linked

---

## Step 9: Open the PR

```bash
git push -u origin <branch-name>

gh pr create --draft \
  --title "<title in the repos.md format, e.g. [ABC-<num>] <what it does>>" \
  --base <base branch from repos.md> \
  --body "$(cat <<'EOF'
## Ticket
<ticket URL — full hyperlink>

## Summary
<what was built — one sentence per AC>

## Acceptance Criteria
- [x] Given ... When ... Then ...
- [x] Given ... When ... Then ...

## Related resources
- [ADR-XXX: <title>](<Notion ADR URL>)
- [PRD: <name>](<Notion PRD URL>)

## Clean Architecture
- [ ] Layer boundaries respected
- [ ] 12-factor compliant

## Test report
<Artifact URL>

| Objective | Status | Verified on |
|-----------|--------|-------------|
| <backend objective> | ✅ VERIFIED | <backend replica> — <gateway/queue/DB> |
| <frontend objective> | ✅ VERIFIED | <frontend dev server> → <backend replica> |
| <objective> | ⬜ NOT COVERED — <reason> | — |

<one line on anything that failed, was not covered, or was found pre-existing>

## Screenshots & video
<!-- required whenever the change alters what an operator sees; drop the heading if it does not -->
<!-- placeholder at PR-create time; filled in by Step 10 once the PR exists -->
_Posted as a comment below._

## Test plan
<how to verify manually — replica backend, dev server frontend>

🤖 Generated with [Claude Code](https://claude.com/claude-code)
EOF
)"
```

**Every resource listed in "Related resources" must be a hyperlink.** No bare ADR numbers or PRD names.

**The `## Test report` heading is mandatory and must carry the Artifact URL.** Reviewers get a
link, not a wall of terminal output. Paste the verdict ledger under it so the PR is readable
without opening the page, but the ledger does not replace the link. If a later commit changes
what was verified, re-run, update the same Artifact, and leave the URL as it is.

**The `## Screenshots & video` heading is mandatory for any operator-visible change.** The media
itself is posted in Step 10, immediately after the PR exists — the heading in the body is the
anchor that makes a missing comment obvious.

---

## Step 10: Post the visual evidence on the PR — frontend changes

**Runs the moment the PR exists, before the ticket moves to In Review.** If the diff touches any
operator-visible surface, the PR does not stand without this comment.

Decide whether it applies:

```bash
gh pr diff <num> --name-only | grep -E '\.(tsx|jsx|css|scss|svg)$|^(web-client|apps/web|src/(app|pages|components))/' | head
```

Any hit — or any backend change that alters what a page renders — means this step applies.

### What the comment carries

| Item | Requirement |
|------|-------------|
| Screenshots | One settled-state shot per surface the change touches, **before and after** for anything that was visibly broken, plus mobile width (375×812) for a layout change |
| Video | A 20–60s recording of the golden path on the session's port over the replica, from the entry point a real user starts at, every action paced 1–2 s like a person (recorded through `_shared/playwright/record.sh`) |
| Context line | What it was run against (the frontend dev server over which backend, the role signed in as) and anything stubbed to capture it |
| Console/network | One line confirming the console and network log were clean during capture — or what was not |

### How to get it there

GitHub's API and `gh` **cannot upload attachments**, so the media reaches reviewers by link and
reaches the user as files:

1. Screenshots are embedded in the report Artifact as `data:` URIs; the video is published as an
   Artifact **supporting file** (`files: {"demo.webm": "<path>"}`) and played from the page with
   a `<video controls>` tag. Keep each binary under 15 MB.
2. Write the comment body to a file in the scratchpad and post it with `--body-file`. Use a file,
   not `--body "$(cat <<EOF …)"` — the body contains backticks, pipes and image markup, and a
   heredoc nested in a command substitution mangles all three.

```bash
SCRATCH=<the session scratchpad directory>

cat > "$SCRATCH/pr-media.md" <<'MD'
## Screenshots & video

**Run against:** <frontend dev server> over <backend replica>, signed in as <role>. Stubbed: <none / what>.
Console and network clean during capture: <yes / what appeared>.

**[▶ Golden-path walkthrough + full test report](<Artifact URL>)** — the video plays on the report page.

| Before | After |
|--------|-------|
| ![before](<artifact-url>) | ![after](<artifact-url>) |
MD

gh pr comment <num> --body-file "$SCRATCH/pr-media.md"
```

3. **Send the raw files to the user with `SendUserFile`** — the screenshots and the `.webm`
   itself, not just links. That is what they drag into the PR if they want the media rendered
   inline on GitHub, and it is what makes this delivery rather than a pointer.
4. Show the same images in the conversation.

If a later commit changes what the media shows, re-capture and edit the same comment — a stale
recording of a superseded flow is worse than none.

---

## Step 11: Wait for green, then update the ticket → review status + link PR

**MANDATORY — always run this once the PR is open, and never end the skill without it.** It follows Step 10 but is never blocked by it: if the media could not be captured, say so and still move the ticket. A PR with no ticket update leaves the board stale and the PR orphaned from its ticket.

0. **Required checks first.** `gh pr checks <num> --watch --required --fail-fast`. A red required
   check (names in `repos.md` `## Gates`) is a fix loop, never a review request: fix, push,
   watch again. Only when every required check is green: `gh pr ready <num>`.
1. Set the ticket status to the profile's `review` value (Notion: `notion-update-page`
   `update_properties`; Jira: transition).
2. **Link the PR — do BOTH where the tracker supports it:**
   - Append a `## PR` section to the ticket body with a hyperlink to the PR. This is the reliable, always-available link.
   - Additionally set the tracker's PR relation if one exists (best-effort; never block on it).
3. If blocker relations changed during implementation (e.g. a blocker was resolved), update them.

Confirm each update succeeded. If a tracker call fails, tell the user which one and ask them to update it manually — do not silently skip it. Report:
```
✅ PR opened: <PR URL>  (ready; required checks green)
✅ Evidence comment posted: <comment URL>   (frontend changes)
✅ Ticket updated: <ticket URL>
✅ Status: <review status>
✅ Ticket Matrix: <artifact URL>
```

4. **Ticket Matrix** — run the `ticket-matrix` skill: set the row's `pr` and `prStatus`, status
   `In Review`, render, publish, show the link. From here on the PR's state drives the ticket:
   merged → `Acceptance Testing`; closed without merge → ask the user for direction. Any later
   `gh pr ready / merge / close` in this session re-runs the matrix sync.

---

## Final report

```
## Ticket Complete: ABC-<num> — <title>
**Notion ticket:** <URL>
**PR:** <GitHub PR URL>
**Test report:** <Artifact URL>
**Status:** In Review

### Blocked by
- [ABC-<num>: <title>](<URL>) — <still blocking / resolved>

### Acceptance Criteria
- [x] Given ... When ... Then ... → <file:line>
- [x] Given ... When ... Then ... → <file:line>

### Related resources
- [ADR-XXX: <title>](<URL>)
- [PRD: <name>](<URL>)

### Verified live
- Backend (<backend replica>): <what was driven through the replica, with the real ids/values it produced>
- Frontend (<frontend dev server> → <backend replica>): <what was clicked through, as which role>

### Screenshots & video
<the settled-state images themselves plus the walkthrough recording, before/after where a visual regression was fixed, each captioned with what it was run against and anything stubbed — omit this section only if nothing visual changed>

### Architecture notes
<any non-obvious decisions made>

### Follow-up (if any)
<out-of-scope items noticed, tech debt flagged>
```

Every item in "Blocked by" and "Related resources" must be a hyperlink.
