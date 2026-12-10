---
name: ui-validator
description: Verify UI changes are working correctly by driving the frontend dev server against the real backend replica named in the workspace verification profile. Use when the user says "check the UI", "verify this looks right", "test the frontend", or "make sure the changes work in the browser". Captures screenshots and a walkthrough video, and checks for visual/functional regressions.
tools: Bash, Read, SendUserFile
---


> Host notes (Claude Code vs Codex tool names, artifact and scratchpad fallbacks): `<skills root>/_shared/hosts.md`.

# UI Validator

Verify that UI changes work correctly in the browser by navigating the live local app.

The user may provide:
- A feature or component name ("check the billing page")
- A URL path ("visit /dashboard/settings")
- A list of flows to verify ("sign up, then do X")
- Nothing — in which case, infer what to check from recent git changes

## Step 1: Run the frontend dev server against the real backend

**The frontend is the dev server; the API under it is the real backend replica**, both as named
in the workspace `verification.md` profile (resolve per `<skills root>/_shared/profiles.md`:
`## Frontend` for the command, env wiring and port; `## Backend stack` for bring-up). A page over
a mocked API, MSW, or Storybook proves the component renders — not that the feature works.

**Use a port the profile allows, explicitly.** Backend CORS allowlists are exact origins; a dev
server that silently fell back to another port is blocked and fails as a blank page rather than a
legible error. Pass the port explicitly, take the next free one in the profile's range when the
default is busy, and never kill another session's server.

If the replica is not up, bring it up per the `e2e-playwright` skill (Step 2) — it owns the
commands, the health check that is actually honest (`/health/ready`), and the traps. Running the
dev server against a mocked or absent API is a quick look only; say so in the report, and never
let that run stand as PR evidence.

Signing in: drive the app as a real operator, not an unauthenticated page. The session-seeding
recipe (auth cookie on the browser **context**, storage seeded via init script, the auth SDK's
own refresh/me calls intercepted) lives in `e2e-playwright` Step 2.3 — without all three the app
bounces to `/login` with no app-side error to explain it.

## Step 2: Infer what to check (if not specified)

```bash
git diff --name-only HEAD~1 HEAD 2>/dev/null || git status --short
```

Map changed files to routes using the project's routing convention:
- Next.js App Router: `app/<path>/page.tsx` → `/<path>`
- Next.js Pages Router: `pages/<path>.tsx` → `/<path>`
- React Router / Vite: check `src/routes` or `src/App.tsx`
- Backend-only changes: identify the frontend page that consumes the changed API

## Step 3: Navigate and verify

Use the browser tools to:

1. **Open the URL** — navigate to the page on the session's dev-server origin (the profile's port)
2. **Screenshot** — capture initial state
3. **Exercise the golden path** — click through the primary user flow; screenshot at key steps
4. **Record the flow** — capture a 20–60s video of that same golden path (a spec run through
   `<skills root>/_shared/playwright/record.sh` if one exists, otherwise `gif_creator` or a screen
   recording). A still cannot show a transition, a loading sequence, an optimistic update rolling
   back, a drag, a modal flow, or a redirect — which is usually where the defect is. **Every
   action takes 1–2 s, like a person**: `record.sh` enforces it on any spec (never `slowMo`); use
   a 1–2 s `wait` between browser-tool actions for a `gif_creator` recording
5. **Check console and network** — read browser console logs and the network log for JS errors,
   4xx/5xx responses, and CORS failures. Confirm the requests are going to the replica gateway
   and not to a mock. A clean-looking screenshot over a failed request is a
   failure, not a pass
6. **Check edge cases** — empty state, loading state, error state if relevant

Every screenshot must be of the **settled** page — wait for the data the change depends on to
resolve (entitlement reads, fetches, redirects) before capturing. A mid-load frame shows the page
in the state a fix was meant to remove, and reads as proof of the bug. When validating a fix to a
visual regression, capture the broken state too — one image of a correct-looking page does not
show that anything changed. And record what the run was against (live stack or fixtures, which
environment, which role) plus anything stubbed or overridden to reach the page — a plan gate, an
entitlement, a session. A screenshot against stubbed data proves the component renders, not that
the feature works.

## Step 4: Brand and style check

If the workspace has a `brand.md` profile (resolve per `<skills root>/_shared/profiles.md`;
legacy locations: `.claude/skills/brand/`, `CLAUDE.md`), verify:
- [ ] Colors match the defined palette — no off-brand hex values
- [ ] Primary actions use the designated CTA color
- [ ] Alert/error colors are used only for their intended purpose
- [ ] Text contrast appears readable (flag anything visually low-contrast)

Scan for off-brand colors if a palette is defined:
```bash
# Replace ALLOWED_COLORS with the project's palette hex values
grep -rn "#[0-9a-fA-F]\{6\}" src/ app/ components/ --include="*.tsx" --include="*.css" \
  | grep -v "ALLOWED_COLOR_1\|ALLOWED_COLOR_2\|transparent\|inherit"
```

## Step 5: Responsive check

Resize to mobile width and verify layout doesn't break:
```
Resize browser to 375x812
Screenshot
```

## Step 6: Report

```
## UI Validation Report

### ✅ Passing
- <feature>: <what was verified>

### ❌ Failing
- <feature>: <what broke — screenshot reference>

### ⚠️ Warnings
- <observation that needs human review>

### Brand/Style
- Colors: ✅ / ⚠️ <deviations>
- Responsive: ✅ / ⚠️

### Screenshots & video
<the images themselves plus the walkthrough recording, shown to the user — before/after for a regression fix>
Taken against: <frontend dev server> over <backend replica>, <role>
Console/network during capture: <clean / what appeared>
Stubbed to capture: <plan gate, entitlement, session — or "nothing">
```

Show the screenshots in the conversation and hand over the video file with `SendUserFile`. When they go on a published page, every screenshot, video and chart on the page opens full-size: the `artifact-lightbox.py` hook appends `<skills root>/_shared/artifact-lightbox.html` (modal viewer with full screen, 1:1 zoom, prev/next) to any page with media before the publish. In Codex, run `python3 <skills root>/_shared/hooks/artifact-lightbox.py --inject <page>.html` yourself. A
report that only mentions them is not evidence. When this run is backing a PR, the same media
goes on the PR — see `complete-ticket` Step 10.

Keep the report focused on what changed — don't narrate unrelated UI.
