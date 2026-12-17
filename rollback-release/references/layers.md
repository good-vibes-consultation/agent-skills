# Rollback paths per layer

Every command that changes something is a write: show it in the gate format from SKILL.md and run
it only after the user's go. Names in `<angle brackets>` come from the `rollback.md` profile.

## Contents
1. Without a profile: discover the mechanism
2. Re-run an earlier deploy run, or open a revert PR?
3. Functions behind an alias
4. Functions on `$LATEST`
5. Container services (ECS)
6. SSR frontends and the CDN (OpenNext on Lambda + CloudFront + S3)
7. Git: revert the promotion merge
8. Infrastructure as code
9. Config and secrets

## 1. Without a profile: discover the mechanism

Read-only, before proposing anything:
- The deploy workflows: what triggers them (push to which branch, path filters), whether they can
  be dispatched for this environment, and which jobs run after the deploy (announcements, content
  publishes, migrations).
- How artifacts are named: image tag = commit SHA? Are ECR tags immutable? Is the zip key named
  by SHA? This decides whether an earlier build still exists to point back to.
- How traffic reaches the code: an alias (API Gateway or a function URL on `<fn>:live`) or the
  unqualified function; an ECS service; a CDN in front.
- Where state lives (Terraform backend) and which applies CI runs on its own.
- Retention: ECR lifecycle rules, Lambda versions kept, S3 artifact keys, CI re-run window.
Write what you found into a new `rollback.md` profile at the end, so the next rollback starts there.

## 2. Re-run an earlier deploy run, or open a revert PR?

| | Re-run the last good run | Revert PR on the env branch |
|---|---|---|
| Speed | Minutes; reuses images already in the registry when tags are immutable SHAs | PR + CI + merge + full deploy |
| What it deploys | The old commit's code, workflow file, variables and infrastructure code | The branch head with the bad change removed |
| Drift afterwards | The branch head still holds the bad code; the next push redeploys it | None; the branch matches what runs |
| Side effects | Every job in the run fires again: migrations (no-op if none pending), announcements to a release hub, content publishes | A new push: announcements and publishes fire for the revert range |
| Limits | GitHub re-runs only runs younger than 30 days; `gh run rerun <id>` re-runs the whole run, `--job <id>` also re-runs that job's dependents | Branch rules from `repos.md` |

Commands (read the run first, then gate the re-run):

```bash
gh run list --repo <owner/repo> --workflow <deploy workflow> --branch <env branch> --limit 5 \
  --json databaseId,headSha,conclusion,createdAt,event
gh run view <run id> --repo <owner/repo> --json jobs --jq '.jobs[] | [.name,.conclusion] | @tsv'
gh run rerun <run id> --repo <owner/repo>            # WRITE
```

Use a re-run or a pointer move to restore service, and a revert PR to make it durable. If the
pipeline only deploys on push and cannot be dispatched for this environment, the re-run or a
pointer move is the only fast path.

## 3. Functions behind an alias

API Gateway or a function URL invokes `<fn>:<alias>`, and each deploy publishes a version and
moves the alias. A published version is immutable: it snapshots the code **and** the environment
variables, so pointing back restores both.

```bash
# Read
aws lambda get-alias --function-name <fn> --name live
aws lambda list-versions-by-function --function-name <fn> --query 'Versions[-5:].[Version,LastModified]'
aws lambda get-function --function-name <fn> --qualifier <v> --query 'Code.ImageUri'   # tag = commit
aws lambda get-provisioned-concurrency-config --function-name <fn> --qualifier live

# WRITE: point the alias back (and clear any weights in the same call)
aws lambda update-alias --function-name <fn> --name live --function-version <previous v> \
  --routing-config '{"AdditionalVersionWeights":{}}'
# Undo: the same command with <bad v>
```

- **Weighted-alias trap.** An alias left with `AdditionalVersionWeights` (for example by a deploy
  cancelled mid-apply) makes `PutProvisionedConcurrencyConfig` fail with "Alias with weights can
  not be used with Provisioned Concurrency", and every later deploy fails. Always pass the empty
  routing config, and check `get-alias` shows `RoutingConfig: null` afterwards. Do not use weights
  for a gradual rollback on a function with provisioned concurrency.
- **Provisioned concurrency follows the alias.** When the alias moves, Lambda de-allocates the
  old version's PC and allocates it for the new one; until the status is READY again, requests
  run on demand and pay cold starts (seconds for a large NestJS boot). Expect a short latency bump,
  and check `get-provisioned-concurrency-config` reaches READY. If AWS still reports the alias as
  weighted for a moment after clearing it, wait and retry; do not re-run a deploy in a loop.
- **Drift.** Terraform's alias resource still names the bad version. The next deploy publishes a
  new version from the branch head and moves the alias there, which is what the revert PR relies
  on. Until then, do not re-run the bad deploy.
- Schedules and event mappings that invoke the function unqualified (not through the alias) keep
  running `$LATEST`. Check what invokes the function before assuming the alias covers everything.

## 4. Functions on `$LATEST`

Functions with no alias (queue workers, webhooks with no provisioned concurrency) have nothing to
point back to; restore the previous artifact.

```bash
# Read: current image and whether the previous one still exists
aws lambda get-function --function-name <fn> --query 'Code.ImageUri'
aws ecr describe-images --repository-name <repo> --image-ids imageTag=<previous sha>

# WRITE: image functions
aws lambda update-function-code --function-name <fn> --image-uri <registry>/<repo>:<previous sha>
aws lambda wait function-updated-v2 --function-name <fn>
# WRITE: zip functions
aws lambda update-function-code --function-name <fn> --s3-bucket <bucket> --s3-key <prefix>/<previous sha>.zip
```

- This restores code only, not environment variables. If the release changed the function's
  environment or IAM, the old code may need the old values too: compare
  `get-function-configuration` with the previous Terraform variables, or use the re-run path.
- For a queue worker, decide what to do with messages the bad code is failing on: let them retry
  after the code is restored, or pause the event source mapping first
  (`aws lambda update-event-source-mapping --uuid <id> --no-enabled`, a write) so they are not
  sent to the dead-letter queue while you work.
- Confirm by digest, not by exit code: `get-function --query Code.ResolvedImageUri` must show the
  previous image's digest.

## 5. Container services (ECS)

```bash
# Read
aws ecs describe-services --cluster <cluster> --services <service> \
  --query 'services[0].[taskDefinition,deployments[].[status,taskDefinition,rolloutState]]'
aws ecs describe-task-definition --task-definition <family>:<rev-1> \
  --query 'taskDefinition.[status,containerDefinitions[].image]'
```

- If the previous revision is ACTIVE: `aws ecs update-service --cluster <cluster> --service
  <service> --task-definition <family>:<rev-1>` (WRITE), then `aws ecs wait services-stable`.
- If it is INACTIVE (Terraform deregisters the old revision on every deploy), AWS does not let
  new tasks or a service update use it. Register a copy as a new revision, then point the service
  at that:

```bash
aws ecs describe-task-definition --task-definition <family>:<rev-1> --query taskDefinition > td.json
# remove the read-only keys before registering
jq 'del(.taskDefinitionArn,.revision,.status,.requiresAttributes,.compatibilities,.registeredAt,.registeredBy,.deregisteredAt)' td.json > td-new.json
aws ecs register-task-definition --cli-input-json file://td-new.json          # WRITE
aws ecs update-service --cluster <cluster> --service <service> --task-definition <family>:<new rev>   # WRITE
aws ecs wait services-stable --cluster <cluster> --services <service>
```

- A deployment circuit breaker with rollback only catches tasks that fail to start or pass
  health checks; it does not catch a running task with a logic bug.
- Long-lived connections (media streams, websockets) drop when old tasks stop. Prefer a quiet
  moment, or accept and say it.
- The old revision also restores the old secrets references and environment.
- Drift: Terraform still names the new revision; the durable PR redeploys.

## 6. SSR frontends and the CDN (OpenNext on Lambda + CloudFront + S3)

Parts that a deploy changes: the server function (zip uploaded under a SHA-named key, published
as a version, CloudFront calls the alias's function URL), the static assets synced to S3 (hashed
`/_next/static/<build id>/` files and unhashed files at the root), CloudFront functions and
behaviours (Terraform), and an invalidation.

Fast path, when the server function has an alias:
1. Find the version for the last good build (`live-state.sh --alias <ssr fn>`; match its
   LastModified to the good deploy run).
2. WRITE: `aws lambda update-alias --function-name <ssr fn> --name live --function-version <v>
   --routing-config '{"AdditionalVersionWeights":{}}'`.
3. Check the old build's assets still exist: `aws s3 ls s3://<bucket>/<prefix>/_next/static/<old build id>/`
   (`live-state.sh --assets` lists build ids by upload time). If the sync runs without `--delete`,
   they are there. Unhashed root files (favicon, service workers) are the new build's; say so.
4. WRITE: `aws cloudfront create-invalidation --distribution-id <id> --paths '/*'`, then
   `aws cloudfront wait invalidation-completed --distribution-id <id> --id <inv id>`.
5. Verify: the page HTML carries the old build id (`live-state.sh --html <url>`), and the app
   loads with no chunk 404s in the browser console.

Without an alias: `update-function-code` with the previous `server-<sha>.zip`, then steps 3 to 5.

Not covered by a pointer move:
- **CloudFront functions** keep only DEVELOPMENT and LIVE stages, no history. Restore by
  republishing the old code from git (`aws cloudfront update-function` with the old source and
  ETag, then `publish-function`, both writes) or by redeploying the old commit.
- **CloudFront behaviours, headers, CSP and origins** are Terraform; restore by redeploying the old
  commit (re-run) or a revert PR. A CSP that blocks the app's own API calls looks like dead
  requests with no error.
- **Build-time values** (`NEXT_PUBLIC_*`) are baked into the bundle; an old build carries old
  values. Check they still point at live hosts.
- **Content keyed by build version** (guide content under `/guide/<app version>/`) may be missing
  for the old build; see `release-comms.md`.

## 7. Git: revert the promotion merge

The durable path for code. Promotions land as merge commits on the env branch.

```bash
git fetch origin <env branch>
git log origin/<env branch> --first-parent --oneline -5        # find the promotion merge M
git switch -c revert/<slug> origin/<env branch>                # WRITE (local only)
git revert -m 1 --no-edit <M>                                  # parent 1 = the env branch before M
```

- `-m 1` keeps the env branch's own line and removes everything the promotion brought in.
- **Keep the migration files.** Restore the migrations directory from M after reverting
  (`git checkout <M> -- <migrations dir> && git commit --amend --no-edit`) so the tree's migration
  history still matches the database ledger, and revert only the schema file and code. Old code
  runs fine on additive schema (`migrations.md`), and the deploy's migrate step then has nothing
  pending.
- Open the PR against the env branch per `repos.md` (title, body, links), and say in the body
  what it removes, that migrations stay, and that the PR must merge with a merge commit. Merging
  is the human's call; the push deploys and fires the pipeline's announce/publish jobs.
- **Revert of the revert.** Git now considers the promoted commits merged, so the next promotion
  from uat (which still contains them) brings nothing back and the revert silently wins. To
  re-land, first revert the revert commit on a branch off the env branch (or as the first commit
  of the next promotion branch), then add the fix. Write this into the re-land ticket.
- **Do not merge the revert back into uat or development** unless the human wants the work gone
  there too; the usual path is to fix forward on development and promote again.
- If only one feature in the promotion is bad, a narrower revert of that feature's commits (or a
  hotfix PR) beats reverting the whole promotion. Check that companion PRs in the other repos do
  not depend on it.

## 8. Infrastructure as code

- Never run an untargeted apply to "put things back". Roll forward with a targeted change:
  `terraform plan -target=<resource> -out=t.tfplan`, show the plan, apply only when the plan line
  is exactly the intended change (WRITE).
- Know which roots CI applies on its own after merge, and cancel queued apply runs the profile
  says must not run unattended.
- A redeploy of an older commit also re-applies that commit's function root (variables,
  permissions, alarms). Read the diff of `infra/` between the two commits before choosing the
  re-run path.

## 9. Config and secrets

- Secrets Manager keeps `AWSPREVIOUS`: compare stages, then move `AWSCURRENT` back.

```bash
aws secretsmanager list-secret-version-ids --secret-id <secret> \
  --query 'Versions[].[VersionId,VersionStages,CreatedDate]'
aws secretsmanager update-secret-version-stage --secret-id <secret> --version-stage AWSCURRENT \
  --move-to-version-id <previous id> --remove-from-version-id <current id>      # WRITE
```

- Never print secret values; compare hashes (`... | shasum -a 256`) when you must show a
  difference.
- **Recycle the consumers.** Values read at cold start stay in warm environments, and provisioned
  concurrency keeps them for hours. A redeploy of an unchanged commit is a Terraform no-op and
  recycles nothing. What does recycle: a configuration change on the function (`$LATEST`
  functions take it directly; for an aliased function, publish a version and move the alias,
  which reallocates provisioned concurrency), or `aws ecs update-service --force-new-deployment`
  for containers. Each is a write; the configuration change is Terraform drift until the next
  deploy.
- Health checks often only test that a value is present. Prove the value is right with a real
  flow (for example a real staff SSO sign-in after an SSO tenant change).
