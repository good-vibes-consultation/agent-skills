---
name: e2e-playwright
description: Run E2E tests against a real stack (the backend replica and frontend dev server named in the workspace verification profile) and produce the published test report that gates a PR. Use when the user says "run e2e tests", "check playwright", "verify the flow end-to-end", "verify on the real stack", or "write up the test report". Brings the backend up, drives the frontend dev server against it, captures screenshots and video, and publishes the evidence report as an Artifact.
tools: Bash, Read, Write, Artifact, Skill, SendUserFile
---


> Host notes (Claude Code vs Codex tool names, artifact and scratchpad fallbacks): `<skills root>/_shared/hosts.md`.

# E2E Playwright Test Runner

Run E2E tests against the **real backend replica** (named in the workspace `verification.md` profile), interpret results, capture the visual evidence,
and publish the test report.

Steps 1–5 are run mechanics. **Steps 6–7 are the canonical test-report format for every kind of
verification run** — unit, integration, e2e, and live/manual runs against a real stack.
`complete-ticket` and `pr-review` require that report before a PR is opened or marked ready, so
follow Steps 6–7 even when the run had nothing to do with Playwright.

**Two rules override everything else in this skill:**

1. **Every feature is verified on a real stack, both halves.** The **backend runs on the
   real replica**; the **frontend is the dev server, pointed at that replica**, both as the
   workspace `verification.md` profile names them. A change verified only by unit tests, only against fixtures, or only against a
   mocked API is `⬜ NOT COVERED`, not verified — however green the suite is.
2. **Anything an operator can see produces screenshots *and* a video**, captured on the replica,
   embedded in this report, posted on the PR, and shown to the user in the conversation.

## Step 1: Orient to the project

```bash
# Find playwright config
ls playwright.config.ts playwright.config.js 2>/dev/null
cat playwright.config.ts 2>/dev/null | head -40

# Find test scripts in package.json
cat package.json | grep -A2 '"test\|e2e\|playwright"'

# List available e2e specs
find . -name "*.spec.ts" -path "*/e2e/*" | head -20
```

Note the base URL, test directory, and any env vars the config requires.

## Step 2: Stand up the stack — backend replica + frontend dev server

### 2.1 Find the project's replica commands

```bash
node -e "const s=require('./package.json').scripts;Object.keys(s).filter(k=>/localcloud|replica|localstack/.test(k)).forEach(k=>console.log(k,'::',s[k]))"
grep -rn -i "localcloud" CLAUDE.md README.md 2>/dev/null | head -30
```

Run this from each service root — in a multi-repo workspace the scripts usually live in the
backend repo, and the web client owns its own build/serve scripts.

**The workspace's `verification.md` profile is the authority** (resolve it per
`<skills root>/_shared/profiles.md`): it lists the bring-up commands, the honest readiness
check, the env wiring the frontend needs, the verifier scripts by surface, the traps, and what
cannot run locally. Read it before touching the stack; the package.json scan above is the
fallback for a workspace without one.

**Only `/health/ready` is honest.** `GET /health` answers before the app boots and returns 200
against a dead database; `docker ps` reports `healthy` throughout; a TCP probe sees an accept
with nothing behind it. All three can agree with each other and all be wrong.

### 2.2 Backend half — required for every feature

- Exercise the **deployed-shaped path** (gateway → function → DB/queue/cache) with a real
  request or a real event, not a direct service-class call inside a test harness.
- Pull **real identifiers and values out of the replica**: row ids, SIDs, job ids, HTTP statuses,
  before/after column values. Query the replica DB for the after-state rather than trusting the
  response body.
- Run the **existing verifier scripts for the surface you touched** and quote them by name with
  their counts. A relevant verifier you skipped is a gap in the ledger.
- If the change enqueues anything, prove the **consumer** ran — not just that the job was queued.

### 2.3 Frontend half — the Next.js dev server, pointed at the replica

**Run the frontend dev server and point it at the real backend.** A deployed bundle is a
deploy-shape artifact, not the development loop — the dev server gives hot reload and readable
stack traces, and the API underneath it is still the real one. The command, the env wiring and
the port rule come from the `## Frontend` section of `verification.md`.

- **Use a port the profile allows, explicitly.** Backend CORS allowlists are usually exact
  origins; a dev server that silently fell back to another port is blocked and fails as a blank
  page rather than an obvious error. Pass the port explicitly, take the next free one in the
  profile's range when the default is busy, and never kill another session's server.
- **The data on screen must come from the replica API**, not from a mock, a fixture, or MSW.
  Confirm it in the network log — requests going to the replica gateway origin. If any response
  was stubbed to get the page to render, that objective is `⚠️ PARTIAL` and the stub is named in
  the report.
- **Drive it as a real logged-in operator**, not an unauthenticated page.
- **Read the browser console and network log** on every page visited — a clean-looking screenshot
  over a 500 is a failure, not a pass.
- **Session seeding:** follow the `## Auth seeding` section of `verification.md` exactly; auth
  SDKs commonly wipe a half-seeded session on boot with no app-side 4xx, so a bounce to the login
  page is a seeding problem before it is a product bug.

### 2.4 If the replica genuinely cannot run

Say so — in the ledger, as `⬜ NOT COVERED`, with the reason (Docker unavailable, no LocalStack
token, a bring-up failure you could not resolve) and what you ran instead. This applies to the
frontend too: a dev server running against a mocked or absent API verifies rendering, not the
feature. **Do not relabel a fixture or unit-test run as verification.** Tell the user; they may
want to unblock the replica rather than accept the gap.

## Step 3: Check for third-party pre-flight requirements

Some test suites require external service setup before running (e.g. webhook listeners, test account alignment, seeded data). Check:

```bash
# Look for setup notes
grep -r "BEFORE\|pre-flight\|setup\|NOTE" e2e/ --include="*.ts" -l
cat e2e/README.md 2>/dev/null || cat README.md | grep -A 20 -i "e2e\|playwright"
```

Flag any required manual steps to the user before running.

## Step 4: Run tests

If the user specifies test files, run those. Otherwise run the full suite:

```bash
# Full suite
npx playwright test

# Specific file
npx playwright test <spec-file>

# With common env vars (adapt to project)
PLAYWRIGHT_SKIP_WEBSERVER=1 \
  PLAYWRIGHT_BASE_URL=$FRONTEND_ORIGIN \   # the session's dev-server origin from the profile
  npx playwright test <spec-file>
```

Check `package.json` for a pre-configured `test:e2e` script first — prefer it over raw `npx playwright test`.

**Record video on any run that touches the UI** — the recording is the PR evidence, so capture it
during the run rather than trying to reconstruct it afterwards. **Every recording goes through
the harness recorder**, which forces human pacing (1–2 s after every action, typing character by
character) and turns video on for every browser context whatever the project config says:

```bash
<skills root>/_shared/playwright/record.sh <spec> --trace=on
# videos land in test-results/human-pace-videos/*.webm (newest listed when the run ends);
# a project whose config already records video keeps its own test-results/<test>/video.webm
```

Point the run at the session's dev server (which is itself pointed at the replica API), with
the web server already running — not started by Playwright on an arbitrary port:

```bash
PLAYWRIGHT_SKIP_WEBSERVER=1 PLAYWRIGHT_BASE_URL=$FRONTEND_ORIGIN <skills root>/_shared/playwright/record.sh <spec>
```

`playwright test` has no `--video` flag; a bare `npx playwright test` with video turned on in the
config or a `recordVideo` context records at machine speed and the `video-pace-guard` hook refuses
it. Knobs: `HUMAN_PACE_MIN_MS` / `HUMAN_PACE_MAX_MS` (default 1000–2000), `HUMAN_PACE_TYPE_MS`
(60 per character; 0 = instant fill), `HUMAN_PACE_VIDEO_DIR`.

For a flow that has no spec yet, drive it with the browser tools and capture the walkthrough with
`gif_creator` (Chrome MCP), or record the screen with `ffmpeg`/`screencapture -v`. A scripted
Playwright video is preferred — it re-runs.

**Every action in a video takes 1–2 seconds, like a person doing it.** A reviewer must see each click, keystroke and page change land before the next one starts; a machine-speed recording is unreviewable. The recorder above enforces it on any spec, plain `@playwright/test` included, by patching Playwright itself in the worker (`_shared/playwright/human-pace-preload.cjs`): assertions, waits and timeouts are untouched, so the suite runs at full speed outside the recorder. Never use `slowMo`. Where the flow pauses on the operator (reading a dialog), add `await page.waitForTimeout(1500)`. Driving the browser by hand (`gif_creator`, screen recording): wait 1–2 s between actions.

## Step 5: Interpret results

| Symptom | Likely cause |
|---------|-------------|
| Connection refused on frontend port | Frontend not running |
| Connection refused on API port | Backend not running |
| Auth redirect / 401 errors | Test user not seeded or session not established |
| Webhook / event not received | External listener not running or account mismatch |
| Timeout on page load | Service running but slow to start — add a wait |
| Selector not found | UI changed and selector is stale |
| Redirect to `/login` with no app-side 4xx | Session seed wiped by the auth SDK — see 2.3 |
| CORS failure from the browser | Dev server is on a port outside the profile's allowed range — the gateway allowlist is a list of exact origins (`allow_credentials` forbids `*`) |
| `P1001` / DB unreachable against a "healthy" stack | Replica Postgres is down behind a green `docker ps` — check `/health/ready`, then `:pro:down` + restart |

## Step 6: Write the test report

A test report is **evidence of what was verified**, not a claim that tests pass. "All green" is
not a report. Write the report against this structure, in this order.

### 6.1 — Verdict ledger (first thing on the page, before any detail)

One row per objective — an acceptance criterion, a user-facing behaviour, a migration step. Not
one row per test file.

| Objective | Status | Evidence |
|-----------|--------|----------|
| <what was supposed to work> | ✅ VERIFIED | <the identifier or value that proves it> |
| <objective> | ⚠️ PARTIAL | <what part is proven, what part is not> |
| <objective> | ❌ FAILED | <the failure> |
| <objective> | ⬜ NOT COVERED | <why it was not exercised> |

Use exactly these four statuses. A reader must be able to stop after this table and know where
the change stands.

**Every feature gets a backend row and a frontend row.** If the change has a UI, the ledger
carries at least one objective verified in the browser on the session's dev-server port and at least one verified
through the replica's API/queue/DB — a single row covering "the feature works" hides which half
was actually exercised. Name the target in the evidence cell (`<frontend dev server> → <backend replica>`,
`<backend replica> api gateway`) so a reader can see it was not a fixture run.

### 6.2 — What was run

| Suite | Command | Counts | Result |
|-------|---------|--------|--------|
| Unit | `npm test -- --testPathPattern=<module>` | 42 passed / 0 failed | ✅ |
| E2E | `npx playwright test <spec>` | 7 passed / 1 failed / 2 skipped | ❌ |
| Live | 4 inbound calls to `+1555…`, 3 SMS survey runs | 4 / 4 completed | ✅ |

Every row needs the literal command (or the literal manual action) and real counts. "Tests were
run" without a command is not admissible.

### 6.3 — Per-objective evidence

One table per objective, holding **real identifiers and real values** pulled from the run — row
ids, call SIDs, message SIDs, job ids, HTTP statuses, DB column values before and after. Never
write "works", "confirmed", or "as expected" in an evidence cell.

| Step | Expected | Observed |
|------|----------|----------|
| Inbound call accepted | Call row created, `status=IN_PROGRESS` | `callSid=CA3f…9b1`, `status=IN_PROGRESS` at 14:02:11Z |
| Capture written | `ObjectData.value` set | before `null` → after `"Yes"` (`objectDataId=cm4x…`) |

If an objective cannot be backed with a concrete value, its ledger status is `⚠️ PARTIAL` or
`⬜ NOT COVERED` — not `✅ VERIFIED`.

**A check that cannot fail is not evidence.** Before recording a fix as `✅ VERIFIED`, confirm the
check fails without the fix — revert the change, or force the condition it depends on (throttle
the network, delay the response, seed the slow path). A test that passes against the broken code
too, because the race was always won locally or the fixture never reached the path, has proven
nothing; that row stays `⚠️ PARTIAL` until it has been made to fail.

### 6.4 — Screenshots and video of anything an operator can see

**A change that alters the rendered UI carries both a screenshot of the final state and a video
of the flow in this report**, and the same media goes on the PR and into the conversation with
the user — a link the user has to click through is not delivery.

**Screenshots**

- **Capture the settled state.** Wait for the thing being demonstrated to resolve — the
  entitlement read, the fetch, the redirect — before the shutter. A mid-load frame shows the page
  in exactly the broken state the fix removed, and it will be read as proof of the bug.
- **A fix to a visual regression needs before *and* after.** One image of a correct-looking page
  does not show that anything changed.
- **One shot per surface the change touches**, plus the mobile width (375×812) for any layout
  change, plus the empty/loading/error state where the change affects it.
- **Say what it was taken against.** the frontend dev server over which backend, which role. A
  screenshot against stubbed data proves the component renders, not that the feature works.
- **Name every stub.** If a plan gate, entitlement, auth session, or API response had to be
  overridden to get the shot, state it under the image — that override is usually a finding in
  its own right, not a detail.

**Video — required for every operator-visible change**

A still frame cannot show a transition, a loading sequence, an optimistic update rolling back, a
drag, a modal flow, or a redirect. The video is what makes those reviewable.

- **Record the golden path of the change, end to end**, on the session's dev-server port over the replica API, as a
  logged-in operator —
  from the entry point a real user starts at, not from a deep link into the fixed component.
- **Keep it short and unedited** — 20–60 seconds. Trim to the flow under test; do not speed it up
  past what a reviewer can follow.
- **Human pace: 1–2 s per action.** Record through `record.sh` (Step 4) or pause 1–2 s between
  hand-driven actions, so every step is visible before the next begins. A recording where the
  flow completes in under a second per step is re-recorded, not trimmed.
- **`.webm` (Playwright) or `.gif`.** Keep it under ~10 MB so it embeds; an Artifact caps binary
  files at 15 MB. Shorten the flow rather than degrading the frame rate to fit.
- **Caption it** with the same context as a screenshot: what it was run against, which role, what
  was stubbed.
- **A bug fix records the failure too** where the replica can still reproduce it (stash the fix,
  record, restore) — a video of a working flow does not show that anything was broken.

If the UI could not be captured at all, the objective is `⬜ NOT COVERED` with the reason — not
`✅ VERIFIED` on the strength of a passing unit test.

### 6.5 — What failed or was not covered

State this plainly, in its own section, even when the overall run is green. **A report that
lists only successes is not a report.** If genuinely nothing failed, still name the coverage
boundary — which paths, environments, providers, or roles were never exercised.

- Failing test names with the first error line
- Root cause per failure: real regression / infrastructure or environment issue / stale selector / test-data problem
- Paths deliberately skipped, and why

### 6.6 — Verdict-vs-cause divergences

Where a run's overall verdict does not reflect what the change under test actually did — a
carrier misclassification, a flaky third party, a runner disk exhaustion, a seeded-data gap —
**say so explicitly with the evidence, and do not report it as either a plain pass or a plain
fail.** Then re-run and report the repeat.

```
Run 1 verdict: fail — carrier returned `undelivered` (error 30007, handset filtering).
Not attributable to the change: the outbound record shows `status=sent`, `providerRef=SM1a…`,
i.e. the code did its half. Re-ran on a different destination number → Run 2 delivered.
```

### 6.7 — Pre-existing defects surfaced by the testing

Report these **separately from the change under test**, with the evidence that they are
pre-existing — the diff analysis showing the change does not touch the path, a reproduction on
the base branch, or the commit that introduced it. Do not fold them into the change's verdict,
and do not quietly fix them inside the same PR.

### 6.8 — What this does NOT establish

Close with the limits of the run: environments not tested, scale not exercised, race conditions
not provoked, permissions or tenants not covered, anything verified by proxy rather than
directly. This section is mandatory.

---

## Step 7: Publish the report as an Artifact

The report goes to reviewers as a link, not as a wall of terminal output.

1. Load the `artifact-design` skill before writing the page.
2. Write the report as a self-contained `.html` file in the scratchpad directory.
3. Publish it with the `Artifact` tool. Title it after the change under test (a short noun
   phrase — e.g. "Post-call capture verification"), and give it a stable `favicon`.
4. Hand the URL back. `complete-ticket` and `pr-review` put it in the PR body under a
   `## Test report` heading.

Keep the terminal summary to the verdict ledger plus the URL — the detail lives on the page.

**Every asset opens full-size.** Every screenshot, video and chart on the page opens full-size: the `artifact-lightbox.py` hook appends `<skills root>/_shared/artifact-lightbox.html` (modal viewer with full screen, 1:1 zoom, prev/next) to any page with media before the publish. In Codex, run `python3 <skills root>/_shared/hooks/artifact-lightbox.py --inject <page>.html` yourself.

**Getting the media onto the page.** The Artifact CSP blocks external image and media hosts, so
nothing can be hot-linked:

- **Screenshots** — embed in the HTML as `data:` URIs.
- **Video** — publish it as a **supporting file** and reference it by relative path, which keeps
  the page small and avoids a multi-MB base64 blob:

  ```
  Artifact(file_path: "<scratch>/report.html",
           files: {"demo.webm": "<scratch>/test-results/<test>/video.webm"})
  ```
  ```html
  <video src="demo.webm" controls playsinline width="900"></video>
  ```

  Binary files cap at 15 MB each. A `.gif` can be inlined as a `data:` URI if it is small, but a
  supporting file is the better default.
- **Hand the raw files to the user too** with `SendUserFile` — the screenshots and the video
  itself, not just the report link. GitHub's API and `gh` cannot upload attachments, so the
  local files are what the user drags into the PR if they want the media inline on GitHub.

Re-running tests after a fix **updates the same Artifact** (same file path, or the same `url`)
rather than publishing a second one, so the PR link never goes stale. Re-record the video when
the behaviour it shows changes — a stale recording of a superseded flow is worse than none.
