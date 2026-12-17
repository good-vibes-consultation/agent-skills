---
name: publish-release
description: Take a release from "verified in the pre-production environment" to "published in production". Opens the promotion PRs into the production branch as real merges, gates staff identity before and after the deploy, watches and verifies each production deploy, then readies the product release in the release hub up to the human's Publish click and checks the broadcast afterwards. The release covers the draft notes, the semver version, the release video and poster, the guide renders, the feed and the email. Use it when the user says "publish the release", "promote to production", "promote uat", "ship the release", "cut a release", "release notes", "prepare the production PRs", "is the release ready to publish" or "send the release email", or asks about the draft release, the release video or the release feed, even if they name only one of these steps. Repos, branches, hosts, the hub and its scripts come from the workspace `releases.md` profile.
tools: Bash, Read, Write, Edit, Agent, Artifact, Skill, AskUserQuestion, mcp__notion__notion-search, mcp__notion__notion-fetch, mcp__notion__notion-update-page
---


> Host notes (Claude Code vs Codex tool names, artifact and scratchpad fallbacks): `<skills root>/_shared/hosts.md`.

# Publish Release

One run of this skill moves one release from "verified in the pre-production environment" to
"published in production". The run has two halves:

1. **Ship the code.** Open promotion PRs from the pre-production branch into the production
   branch, one per changed repository. The human merges them. You then watch each deploy and
   verify production.
2. **Publish the product version.** Get the release hub's draft ready: notes, version tag,
   release video, guide renders. The human publishes it, and you verify the feed and the email
   broadcast.

Your role is to prepare, check and report. You do not merge, publish, tag, deploy, apply
Terraform, or write to a production database, bucket or queue. Every such step belongs to the
human, or needs their explicit go-ahead for that one action, because the step cannot be taken
back: a deploy reaches customers, migrations lock tables, and the email reaches every active
customer user. A run that stops at a gate and says why has succeeded.

## Step 0: Resolve the profiles

Resolve these profiles per `<skills root>/_shared/profiles.md`:

| Profile | What it gives this run |
|---|---|
| `releases.md` | **Required.** Environments, branches and hosts; repos in promotion order; production-only files and state keys; migration paths; deploy workflows and how to watch them; identity gates; the hub (repo, workflows, scripts, marker blocks, draft target); the video and guide tooling; post-deploy checks; traps |
| `repos.md` | Repo paths, PR rules, gate commands |
| `tracker.md` | Ticket lookup, status names |
| `verification.md` | How to drive the app as a signed-in user, for the read-only UI sweep |
| `rollback.md` | Read it only if it exists. What to do when a production deploy goes wrong. The `rollback-release` skill owns that path; hand over to it rather than improvising |

If `releases.md` is missing, stop. Ask for:
- the branch names;
- the repos and their deploy workflows;
- the production hosts;
- where the release draft lives.

Do not guess them.

Also read the repo `CLAUDE.md` of every repo in the release, and grep the workspace memory for
"promotion", "release" and the current month. A previous release's traps, such as a squash-merged
promotion or a missing config value, are usually written there.

## The phases

Work through the phases in order. Each phase has a reference file. Read it when you reach that
phase, not before.

| # | Phase | Reference | Done when | Human gate |
|---|---|---|---|---|
| 1 | Preconditions | `references/preconditions.md` | Pre-production verified, PR inventory complete, infra and state diff clean or explained, read-only plans attached, deploy roles and env vars present | None. Report blockers and stop |
| 2 | Promotion PRs | `references/promotion-prs.md` | One ready PR per changed repo, real merge, body per template, stale promotions closed, matrix and tracker updated | Closing a stale PR: ask |
| 3 | Identity gate (before) | `references/identity-gates.md` | Tenant id proven per environment; staff audit read; relinks drafted | Each relink row, after its deploy |
| 4 | Merge, deploy, verify | `references/deploy-verification.md` | Every app deployed green, migrations applied, every check in the profile's post-deploy list passed | The human merges, in profile order; impersonation needs the human |
| 5 | Identity gate (after) | `references/identity-gates.md` | Approved relinks applied, audit re-run shows zero rows to fix (or rows deferred by name) | Per row |
| 6 | Release artifacts | `references/release-artifacts.md` | Draft reviewed, version settled, release video and poster in the draft, guide renders live in production | Any write to the draft or to a production store: ask |
| 7 | Pre-publish checklist | `references/release-artifacts.md` (last section) | `scripts/check-draft.mjs` exits 0, or the human waived each blocker by name | Waivers |
| 8 | Publish | `references/publish.md` | The human published; feed, broadcast and component tags checked | **Only the human publishes** |
| 9 | Outputs | `references/outputs.md` | Matrix row, release report artifact, memory notes | None |

Phases 1–5 ship code. Phases 6–8 can be prepared while the code ships. Publishing waits until
every system in the release is deployed and verified in production, because the email describes
what customers can already use.

## Gates: ask the human before each of these

| Action | Rule |
|---|---|
| Merge a promotion PR | Never. The human merges with **Create a merge commit**, in the profile's order. |
| Close a stale or superseded promotion PR | Ask first. Name the PR and the one that replaces it. |
| Run a data fix in production (e.g. a staff identity relink) | One approval per row. Show the row, the guarded SQL and the expected row count of 1. Offer **defer this row** as an option. |
| Start impersonation or any other session the human owns | The human does it. You read only. You never write to a client organisation. |
| Edit the hub draft (tag, title, body, video block) | Ask first. Show the diff. A changed body also invalidates a composed release video (see phase 6). |
| Upload renders or a release video to a production store; dispatch a non-dry-run guide publish or feed rebuild | Ask first, per run. A dry run first is fine. |
| Dispatch the publish workflow manually without dry run | Never, unless the human names the tag and says to. |
| **Publish the release** | The human clicks Publish, or tells you in plain words to publish this tag. Publishing sends an email to every active production user who has not opted out. It cannot be undone. |
| `terraform apply`, a deploy re-run, a rollback | Not part of this skill. Report it and point at `rollback.md` and the `rollback-release` skill. The human decides. |

Tracker status changes and Ticket Matrix updates follow the `ticket-matrix` skill and need no
extra approval.

## Stop and report

Stop and report instead of working around the problem when:
- a required check is red;
- the infra or state diff walks a production value back;
- a migration is unexpectedly locking;
- a deploy or migration fails;
- `/health/ready` is not ok;
- the tenant hash does not match;
- the draft has more than one open version, or a hand-edited block, or a "Needs attention" line;
- the release video is missing and the human has not waived it.

Each of these is cheap to fix before the next step and expensive after it.

## Scripts (both read-only)

- `scripts/promotion-facts.sh`: one call per repo. It prints heads, trees, ahead/behind counts,
  whether a real merge comes out byte-identical to the source, whether the target's own changes
  are already in the source (so the read-tree recipe is safe), the PRs in range, new migrations
  with lock flags, and the diff of each production-only file. Run it with no arguments for usage.
- `scripts/check-draft.mjs`: the pre-publish checklist for the hub draft. It checks:
  - one open semver draft, higher than the last published version;
  - no near-miss version tags the generator would not see;
  - hash-guarded blocks intact;
  - no "Needs attention" lines;
  - the release-video block present with https poster and video URLs (`--probe` checks they
    answer 200);
  - the customer item headlines.

  It exits 1 on any blocker. `--waive-video` records a human waiver.

## Linking and reporting

Every PR, ticket, workflow run and release named in a reply, PR body or report is a clickable
link, never a bare `repo#123`. Report state as a table: system, PR, merged, deployed, verified,
link. When a step is skipped, say so and give the reason.
