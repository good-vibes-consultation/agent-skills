# Phase 1: Preconditions

Goal: prove the release is ready for production before any PR exists. Everything in this phase
is read-only. Collect the results into one table. That table is the "Preconditions" section of
the release report and feeds the PR bodies.

Names used below come from `releases.md`:
- `PRE`: the pre-production branch, e.g. `uat`.
- `PROD`: the production branch.
- `DEV`: the integration branch.
- The repos in promotion order.

## 1. Pre-production is verified

Pre-production counts as verified only when each of these has evidence:

- **Every app's last deploy on `PRE` is green, and it deployed `PRE`'s current head.** Compare the
  head SHA of the last successful deploy run with `git rev-parse origin/PRE`. If a later commit
  never deployed, it was never verified.
- **The human has accepted the release in pre-production.** Look for the release ticket's status
  (the tracker's acceptance or done role), a comment, or an explicit "uat verified" in chat. If
  none of these exists, ask. Do not infer acceptance from green CI.
- **The pre-production checks in `releases.md` pass.** These are the post-deploy checks run
  against the pre-production hosts: `/health/ready`, staff sign-in, the guide index. Run the
  read-only ones yourself and quote the results.

## 2. Release inventory

For each repo, run the facts script, then list what reaches production:

```bash
<skills root>/publish-release/scripts/promotion-facts.sh \
  --repo-dir <repo path> --from origin/PRE --to origin/PROD \
  --migrations '<migration glob from releases.md>' \
  --infra '<each production-only file or glob from releases.md>'
```

- **PRs in range.** Resolve each number to its title, ticket and merge state:
  `gh pr view <n> --repo <remote> --json number,title,url,mergedAt,baseRefName`. Every PR the
  release ticket names must be merged into `PRE`. A PR merged into `DEV` but not yet promoted to
  `PRE` is not in this release. Say so; never cherry-pick it in.
- **Tickets.** Collect the ticket of every PR (title prefix per `repos.md`), plus the release
  ticket itself. Ask if there is no release ticket. The matrix row and the tracker updates hang
  off it.
- **Required checks.** Read `releases.md` for the production branch's required checks. If it says
  none are enforced, still read every check on the head commit of `PRE` with
  `gh api repos/<remote>/commits/<sha>/check-runs`. A red check that the profile does not list
  as advisory is a blocker. An advisory red check, such as a known Snyk advisory, goes in the PR
  body by name.
- **Ordering.** Apply the profile's promotion order. Usually the API goes before the web app,
  because the new web build calls routes only the new API has. Check the profile's coupled pairs:
  PRs in two repos that must ship together or in order. If a coupled pair would land in the wrong
  order, the release is blocked.

## 3. Production-only values and state keys

Each production-only file the profile lists must either be identical between `PRE` and `PROD`,
or differ only in ways this release intends:

```bash
git -C <repo> diff origin/PROD origin/PRE -- <file>          # per file, or the script's --infra
git -C <repo> diff --stat origin/PROD origin/PRE -- '*/env/prod.tfvars' '*/env/production.s3.tfbackend'
```

- A changed backend file (the state key) is a blocker unless the release ticket says the state
  moves. A wrong key deploys onto an empty state and recreates resources.
- A production value that differs from what production runs today is a blocker unless the
  release intends the change. Examples: a custom domain, an API origin baked into the CSP, a mode
  switch. Quote each diff line in the PR body.
- `package.json` version drift and similar known drifts are listed in `releases.md` with the
  expected answer.

## 4. Read-only Terraform plans

For each Terraform root the release changes, and for every root whose deploy runs
`terraform apply` unattended (the profile names them), run a plan against production state. Use
a scratch worktree of the promotion branch, never the canonical checkout:

```bash
git -C <repo> worktree add <scratchpad>/plan-<repo> origin/PRE     # or the promotion branch
cd <scratchpad>/plan-<repo>/<root>
AWS_PROFILE=<prod profile from releases.md> terraform init -input=false -reconfigure \
  -backend-config=<production backend file>
AWS_PROFILE=<prod profile> terraform plan -lock=false -input=false \
  -var-file=<prod tfvars> <the -var flags the deploy workflow passes>
```

- `-lock=false` matters. A plan that takes the state lock can block a deploy that starts at the
  same moment, and this plan has no reason to hold the lock.
- Summarise each plan as a row of a table: `| App | Plan (add/change/destroy) | What changes |`.
  Any destroy or replace of a stateful resource (a database, a bucket, a queue, a domain record)
  is a blocker until the human accepts it.
- Remove the worktree when you are done.

## 5. Deploy roles and GitHub Environments

- **Roles.** The profile names the production deploy roles and where their policies are defined.
  If the release adds an AWS call, a resource type or a bucket path to a deploy, check that the
  role's policy covers it. Read the policy file, then `aws iam get-role-policy` /
  `list-attached-role-policies` (read-only). A missing grant means the deploy fails halfway
  through. The grant is a separate infra PR that must merge and be applied first.
- **Environment variables.** List the variable names of each production Environment the profile
  names: `gh api repos/<remote>/environments/<env>/variables --jq '.variables[].name'`. Compare
  them with the names the deploy workflows read (`grep -o 'vars\.[A-Z_]*'` across the
  workflows). A variable the new workflow reads but the Environment lacks is a blocker. Never
  print secret values. Print variable values only when the profile marks them non-secret.
- **App config.** Some new config is read at runtime from a secret or parameter store. Examples:
  a tenant id, an allowlist, a mode flag. Check that the key is present in production by name.
  Where the value itself matters, check it with the hash method in `identity-gates.md`.

## Output of this phase

Build a table with one row per check: check, result, evidence (command and count, or a link),
blocker yes/no. If any row is a blocker, stop here and report. Otherwise go on to phase 2.
