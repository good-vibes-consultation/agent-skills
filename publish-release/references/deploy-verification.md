# Phase 4: Merge, deploy, verify

The human merges each promotion PR in the profile's order. After each merge, watch that repo's
deploy to the end. Then verify that app in production before you tell the human the next PR is
safe to merge. Run every check read-only, with read-only credentials where the profile names
them.

## 1. Watch the deploy

```bash
gh run list --repo <remote> --branch PROD --limit 10 \
  --json databaseId,workflowName,status,conclusion,headSha,createdAt,url
gh run watch <id> --repo <remote> --exit-status        # or poll every few minutes
```

- Confirm that the run's `headSha` is the merge commit of the promotion PR
  (`gh pr view <n> --json mergeCommit`). A run on another SHA is not this release.
- Every deploy workflow the profile lists for the repo must finish green. Check path-filtered
  workflows too: a skipped deploy for a changed app is a failure, not a pass.
- **Migrations.** Find the migration job named in the profile and read its log. Confirm each
  migration in the PR's table ran ("applied"). A failed migration blocks every deploy behind it,
  and a half-applied one blocks the next deploy. Stop and point at `rollback.md` and the
  workspace memory on failed-migration recovery.
- The profile's announce or dispatch job (the one that tells the release hub a deploy happened)
  must have run. Its failure does not fail the deploy, but it leaves the hub draft without this
  system's section. Note its run link for phase 6.
- On a long deploy, tell the human the status and an estimated finish every few minutes, if the
  workspace has that convention.

A red deploy means stop. Report the failed job, the error lines and the run link, and point at
`rollback.md`. Do not re-run or roll back without the human.

## 2. Post-deploy checks, per app

Run the checks `releases.md` lists for the app. The usual set:

| Check | How | Pass |
|---|---|---|
| Health | `curl -s https://<api host>/health/ready` | `status: ok`, every dependency `up` |
| Version | the profile's version endpoint, or the deployed function or image tag | equals the merge SHA |
| API error scan | the profile's log query over the 30–60 minutes since the deploy, 5xx and unhandled errors grouped by route | no new error class compared with the hour before the deploy |
| Redirects and hosts | `curl -sI` each host and redirect the profile lists (apex, `www`, old hostnames) | the expected status and `location` |
| Admin sign-in | the human signs in through staff SSO on the admin host | the admin app opens; its first API calls are 2xx |
| Impersonation smoke | **The human starts impersonation** of a client organisation the profile allows. You read: dashboard, list pages and reports load with no API errors in the network log | read-only. Never save, create or send anything inside a client organisation |
| Access logs | the profile's CDN or gateway log location | new objects or entries from after the deploy exist (see the pitfall below) |
| Release feed | `curl -s https://<web host>/releases/index.json` | valid JSON. Before publish it lists the previous version; after publish, the new one |
| Guide index | `curl -s https://<web host>/guide/current.json`, then its `index.json` | `current` points at the deployed web version; listed renders answer 200 |
| UI sweep | a background read-only pass over the main pages as a signed-in operator (the `verification.md` auth recipe, against production, read-only), console and network read on every page | no console errors, no 4xx/5xx |

**Newest-object pitfall.** "Newest object" from `aws s3api list-objects-v2 --query
'reverse(sort_by(Contents,&LastModified))[:N]'` is wrong on a big bucket. The CLI paginates and
JMESPath sorts each page separately, so you see the newest of the oldest 1000 keys. List with a
date-bearing prefix for today (e.g. `<log prefix>/<distribution>.<YYYY-MM-DD>`) and work
backwards, or use `aws s3 ls --recursive s3://<bucket>/<prefix> | sort | tail`. One wrong
"logs stopped" finding went to the human as a compliance gap.

**Impersonation and client data.** Production holds customer data. Read what is on screen, and
never copy rows, screenshots of client records or export files into reports, artifacts or
chat. Name pages and counts, not contents.

## 3. Between repos

Merge the next repo only when the previous one's checks pass. The usual reason is that the web
build calls API routes that exist only in the new API. Tell the human plainly, for example:
"API verified (health ok, 6/6 migrations applied, no new 5xx). Safe to merge web#N with Create
a merge commit."

## 4. Feature-specific checks

For each feature in "What reaches production" that has a production-only switch or a
post-deploy step, check it the way its own ticket's test plan says. Use read-only probes only.
Examples: a guard in report mode, a new queue, a webhook URL. If a check would write (send a
message, create a record), list it as NOT COVERED and give the reason. Do not run it.
