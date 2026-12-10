---
name: pr-review
description: Review the current branch's changes and, when asked, open the PR with the workspace's title format and ticket link. Use when the user says "review my changes", "open a PR", "create a PR", "check my PR", or "is this ready to merge". Checks conventions, types, security, and correctness against the project's standards, and gates READY on live verification of both halves on the real stack plus screenshots and a video for frontend changes.
tools: Bash, Read, Agent, Artifact, Skill, SendUserFile, mcp__notion__notion-search, mcp__notion__notion-fetch, mcp__notion__notion-update-page
---


> Host notes (Claude Code vs Codex tool names, artifact and scratchpad fallbacks): `<skills root>/_shared/hosts.md`.

# PR Review

Review all changes on the current branch against the project's standards before opening a PR.

## Step 0: Resolve the workspace profiles

Per `<skills root>/_shared/profiles.md`, read `repos.md` (base branch, PR title format,
required body headings, required checks, gate commands, conventions) and `tracker.md` (ticket
id pattern, how to find and update the ticket). `verification.md` is used by the
`e2e-playwright` skill for the live-verification gate. Without a profile, fall back to `main`
as the base and the generic checks below, and say so.

## Step 1: Understand the diff

```bash
BASE=<base branch from repos.md, e.g. development>
git fetch -q origin "$BASE"
git log "origin/$BASE..HEAD" --oneline
git diff "origin/$BASE...HEAD" --stat
git diff "origin/$BASE...HEAD"
```

Extract the ticket id from the branch name with the profile's pattern. If there is none, ask
which ticket the PR belongs to before opening a PR (a review can proceed without one).

Identify:
- What feature/fix this implements
- Which parts of the stack are affected
- Total scope (files changed, lines added/removed)

Also read `CLAUDE.md` for any project-specific review conventions.

## Step 2: Conventions check

Walk through changed files and verify against `CLAUDE.md`. In the absence of project-specific rules, apply these defaults:

**TypeScript/JavaScript**
- [ ] No `any` types — explicit types or validated schemas on all values
- [ ] No hardcoded secrets, tokens, or credentials
- [ ] Environment variables used for config values, not magic strings
- [ ] No dead code or commented-out blocks left in

**Naming**
- [ ] Consistent with the surrounding codebase style (don't introduce a different convention)
- [ ] Functions start with verbs; booleans use `is/has/can`

**Backend**
- [ ] Input validated at the boundary before business logic runs
- [ ] Auth checks present on new protected routes
- [ ] External calls have error handling
- [ ] No business logic in route handlers/controllers — belongs in services

**Frontend**
- [ ] No inline styles that bypass the design system
- [ ] Responsive layout not broken
- [ ] Brand colors respected — no off-palette hex values (check `.claude/skills/brand/` if present)

## Step 3: Type-check and lint

```bash
# Find and run the project's lint/typecheck commands
cat package.json | grep -A1 '"lint\|typecheck\|type-check\|tsc"'
npm run lint 2>&1 | tail -20
npx tsc --noEmit 2>&1 | tail -20
```

Do not mark a review as passing if there are type errors or lint failures.

## Step 4: Test coverage

- Are there unit tests for new public functions?
- For bug fixes: is there a regression test?
- Do existing tests still pass?

```bash
npm test -- --testPathPattern="<changed-module>" 2>&1 | tail -30
```

### Live verification — required for a READY verdict

**A branch is not READY until the feature has been exercised on a real stack — the backend on the
real replica, the frontend in the browser against that replica, as the workspace `verification.md` profile names them.** Passing unit tests and a
clean type-check say the units behave; they do not say the feature works. Check the evidence, and
if it is not there, run it — the `e2e-playwright` skill (Step 2) owns the replica bring-up, the
verifier scripts, the frontend wiring, the session-seeding recipe and the traps.

| Half | Where | Accept as verified | Reject |
|------|-------|--------------------|--------|
| Backend | the backend replica (`verification.md`) | A real request or event through the deployed-shaped path, with real ids and before/after values read back out of the replica DB; the profile's verifier scripts run and quoted with counts | A service called directly in a test harness, a mocked repository, "the unit test covers it" |
| Frontend | `next dev` on `:3000`, pointed at the replica | The running app driven as a real logged-in operator, every request in the network log hitting the replica gateway, console clean | A mocked API or MSW, Storybook, a component screenshot in isolation, a dev server on a fallback port |

The dev server must be on **`:3000`** — the replica gateway's CORS allowlist is exactly
`["http://localhost:3000"]`, so any other port is CORS-blocked and renders a blank page rather
than an error.

A change with a UI needs **both** rows in the ledger. One row saying "the feature works" hides
which half was actually exercised — that is NEEDS WORK.

If the replica could not be brought up, that is a `⬜ NOT COVERED` row with the reason, stated in
the verdict — not a silent substitution of fixtures or a mocked API.

### Test report — required for a READY verdict

**A branch is not READY without a published test report.** The report is evidence of what was
actually verified — not a claim that tests pass. Produce it with the `e2e-playwright` skill
(Steps 6–7), which owns the format for every kind of run: unit, integration, e2e, and
live/manual runs against a real stack.

At minimum it carries: a verdict ledger (one row per objective, `✅ VERIFIED` / `⚠️ PARTIAL` /
`❌ FAILED` / `⬜ NOT COVERED`) before any detail; the literal commands and real counts; real
identifiers and before/after values as evidence; **what failed or was not covered, stated
plainly even on a green run**; any run whose verdict came from an infrastructure flake rather
than the change, labelled as such with the evidence and re-run; any pre-existing defect found,
reported separately with the evidence it is pre-existing; and a closing "what this does NOT
establish".

Publish it as an **Artifact** and put the URL in the PR body under a `## Test report` heading. Every screenshot, video and chart on the page opens full-size: the `artifact-lightbox.py` hook appends `<skills root>/_shared/artifact-lightbox.html` (modal viewer with full screen, 1:1 zoom, prev/next) to any page with media before the publish. In Codex, run `python3 <skills root>/_shared/hooks/artifact-lightbox.py --inject <page>.html` yourself.

## Step 5: Security spot-check

- User input validated before use (not passed raw to DB queries or shell commands)
- No SQL string concatenation — parameterised queries only
- Auth/authorisation checks on every new protected resource
- Webhook or inbound event signatures verified before processing payload
- No new CORS or CSP relaxations without explanation
- No secrets in source or logs

## Step 6: Logic review

- Off-by-one errors, missing null/undefined checks
- Unhandled promise rejections or missing await
- Race conditions in concurrent async flows
- Missing error handling on external service calls
- TODO/FIXME comments that should be resolved before merging

## Step 7: Frontend checks (frontend changes only)

Does this step apply?

```bash
git diff main...HEAD --name-only | grep -E '\.(tsx|jsx|css|scss|svg)$|^(web-client|apps/web|src/(app|pages|components))/' | head
```

Any hit — or a backend change that alters what a page renders — means it does.

### 7.1 Visual evidence is mandatory

**A frontend branch is not READY without screenshots and a video**, captured on `:3000` running
against the replica:

- [ ] A settled-state screenshot per surface the change touches — not a mid-load frame
- [ ] Before *and* after for anything that was visibly broken
- [ ] Mobile width (375×812) for any layout change
- [ ] A 20–60s video of the golden path, from the entry point a real user starts at, every action paced 1–2 s like a person (recorded through `<skills root>/_shared/playwright/record.sh`, or 1–2 s waits between hand-driven actions) — a machine-speed recording is NEEDS WORK
- [ ] Each captioned with what it was run against (the frontend dev server over which backend, which role) and anything stubbed
- [ ] Console and network read during capture, and the result stated

Missing media on a frontend change is NEEDS WORK, not a nit. If the PR is already open, the
evidence goes on as a comment (`gh pr comment`) with the media hosted in the report Artifact —
`gh` cannot upload attachments — and the raw files go to the user with `SendUserFile`.

### 7.2 Brand and style

Scan for off-brand colors:
```bash
git diff main...HEAD -- '*.tsx' '*.css' '*.scss' | grep "^+" | grep -i "#[0-9a-fA-F]\{6\}"
```

Cross-reference any hex values against the project's brand guide in `.claude/skills/brand/`.

## Step 8: Report

### Opening the PR (only when asked, and only on READY)

Title and base come from `repos.md` (for example `[<TICKET-id>] <what it does>`, under 72
characters, base `development`). The body carries the profile's required headings: the ticket
hyperlink, summary, `## Test report` with the Artifact URL and verdict ledger, test plan, and
`## Screenshots & video` for operator-visible changes. Open as a draft unless the profile says
otherwise; mark ready only once every required check is green. Then link the PR on the ticket
and move it to the profile's `review` status.

If this review opened a PR, or the branch's PR changed state (ready, merged, closed) during the
review, run the `ticket-matrix` skill before reporting: it records the PR link and state on the
ticket's row, moves the ticket (opened → In Review, merged → Acceptance Testing, closed → ask the
user), and republishes the session's Ticket Matrix. Include the matrix link in the report.

```
## PR Review: <branch-name>
Test report: <Artifact URL>
Ticket Matrix: <Artifact URL>

### Summary
<1-2 sentences on what this PR does>

### ✅ Looks Good
- <item>

### ❌ Must Fix (blocks merge)
- <file:line> — <issue>

### ⚠️ Should Fix (recommended)
- <file:line> — <issue>

### 💭 Nit (optional)
- <file:line> — <minor suggestion>

### Test Coverage
<pass/fail status, gaps>

| Objective | Status | Verified on |
|-----------|--------|-------------|
| <backend objective> | ✅ VERIFIED | <backend replica> — <gateway/queue/DB> |
| <frontend objective> | ✅ VERIFIED | <frontend dev server> → <backend replica> |
| <objective> | ⬜ NOT COVERED — <reason> | — |

### Visual evidence (frontend changes)
<the screenshots and the walkthrough video themselves, shown here — before/after for a regression — or the reason there are none>

### Verdict
READY / NEEDS WORK / BLOCKED
```

Any one of these is NEEDS WORK, not READY:
- a missing or successes-only test report
- a feature not exercised live, or exercised on only one half (backend without the UI, or a UI over a mocked API)
- a frontend change with no screenshots, or with screenshots but no video
