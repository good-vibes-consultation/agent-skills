# Phase 2: Promotion PRs

Open one PR per changed repo, from a `promote/<PRE>-to-<PROD>-YYYYMMDD` branch into `PROD`. Use
the branch-name pattern in `releases.md` if it gives one. A repo whose `PRE` is already fully
merged into `PROD` gets no PR. Say so in the report.

## Build the branch: always a real merge

A promotion keeps the source branch's history. If it squashes, the next promotion conflicts on
every file both branches touched, and production loses the record of what shipped. Work in a
scratch worktree, never in the canonical checkout:

```bash
git -C <repo> fetch origin PRE PROD DEV
git -C <repo> worktree add -b promote/PRE-to-PROD-$(date +%Y%m%d) <scratchpad>/promote-<repo> origin/PROD
cd <scratchpad>/promote-<repo>
git merge --no-ff origin/PRE -m "Merge PRE into PROD"
git diff origin/PRE HEAD --stat          # must be empty, or exactly the intended production-only files
```

`promotion-facts.sh` has already told you which case applies:

| Facts say | Do |
|---|---|
| Real merge is byte-identical to `PRE` | The plain merge above. State "tree byte-identical to `PRE`" in the body. |
| Merge keeps production-only files that `PRE` lacks | The plain merge. `git diff origin/PRE HEAD` must list exactly those files. Quote them. |
| Merge conflicts, **and** `PROD`'s changes since the merge base are all in `PRE` (the script prints `target changes contained in source: yes`) | The read-tree recipe below. |
| Merge conflicts and `PROD` has changes `PRE` lacks | Stop. Production has a hotfix that was never back-merged. Ask whether to back-merge it into `DEV` and `PRE` first. |

**Read-tree recipe.** Use it when history diverged, for example after a squash-merged earlier
promotion. It records a real two-parent merge whose tree is exactly the source:

```bash
git merge --no-commit --no-ff origin/PRE || true     # conflicts are expected here
git read-tree --reset -u origin/PRE                  # take PRE's tree exactly
git commit -m "Merge PRE into PROD (tree of PRE at <sha>)"
git diff origin/PRE HEAD --stat                      # empty
git rev-parse HEAD^{tree} origin/PRE^{tree}          # identical
```

The recipe is safe only when production holds nothing that the source lacks. That is why the
facts check comes first. When the source branch (`PRE`) itself has diverged from `DEV`, use the
same recipe one level down (`DEV` into `PRE`), once you have confirmed that `PRE`'s tree equals
a `DEV` commit.

Push and open the PR only when the human asked you to promote or to open the PRs. If they only
asked whether the release is ready, stop at the facts and the drafted body. Then:
`git push -u origin <branch>` and `gh pr create --base PROD`, **ready, not draft**.

## PR title and body

Title: the `repos.md` title format with the release ticket, e.g.
`[<TICKET>] Promote uat to production (<Month> release)`.

Body, in this order. Every PR and ticket mention is a link:

```markdown
## Ticket
[<TICKET>: <title>](<url>) (<repo> half of the production promotion)

## Summary
A real merge of `PRE` (`<sha8>`, verified on <date>) into `PROD` (`<sha8>`). <No conflicts | read-tree
recipe, because …>. The merged tree is byte-identical to `PRE` (`git diff origin/PRE HEAD` is empty)
<or: differs only in the production-only files below>. <N> non-merge commits.

> [!IMPORTANT]
> **Merge with "Create a merge commit", not squash**, so production keeps PRE's history.
> <Ordering: merge and deploy this before/after <other PR link>, because …>

Supersedes the stale [#<n>](<url>) (<date>), which I'm closing.   <!-- only if one exists -->

## What reaches production
- <one line per customer-visible change or group, with PR links>
- <operator or staff-facing changes, config modes, anything that needs a post-deploy step>

### Infra
- `<file>`: <each changed production value, quoted>; or "production-only values unchanged (`git diff origin/PROD:<f> origin/PRE:<f>` empty)"
- Terraform plan (read-only, `-lock=false`, production state):

| App | Plan | What changes |
|---|---|---|

### Migrations (<N>)
| Migration | Note |
|---|---|
| `<dir name>` | new table / adds a column / index, **not `CONCURRENTLY`** / data backfill |

<Locking note: which tables wait on which statement, `lock_timeout` bounds, and when to deploy (a quiet window).>

## Test plan
- [ ] Every check on this PR green (advisory red checks named: …)
- [ ] After deploy: deploy run green, migrations applied, `/health/ready` ok, no new 5xx
- [ ] <identity gate steps, per row, with approval>
- [ ] <app-specific checks from releases.md>
- [ ] Then <the next repo's PR link>
```

End the body with the attribution line from the session's system reminder, if there is one.

Things that go wrong if skipped:
- **The merge-commit callout.** A squash-merged promotion caused hundreds of add/add conflicts in
  the following release.
- **The migrations table.** A non-concurrent index build blocks writes to that table. The human
  picks the deploy window from this table.
- **The ordering line.** Merging the web PR first broke every save that used a new API field.

## Stale promotions

List the open PRs into `PROD` and into `PRE`:
`gh pr list --repo <remote> --base PROD --state open`. Close an older promotion only after asking.
Name it and its replacement. Then close it with a comment that links the replacement:
`gh pr close <n> --comment "Superseded by <url>"`. An open stale promotion is easy to merge by
mistake.

## Matrix and tracker

- Run the `ticket-matrix` skill. Add or refresh the release ticket's row with every promotion
  PR. Opening the PRs moves the release ticket to the tracker's review status.
- Do not move the feature tickets in the release. Their status follows their own PRs. After the
  release is verified in production, ask the human whether to move them to done.

## Report

Give the human one table: repo, PR link, merge order, tree check, migrations count, blockers.
Spell out what they do next, e.g. "merge api#N with Create a merge commit; I will watch the
deploy". Then wait. Never merge.
