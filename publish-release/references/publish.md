# Phase 8: Publish and post-publish checks

## The publish click belongs to the human

Publishing the draft is the approval. It starts the publish workflow, which does three things:

- **Broadcast.** It sends one message to the production background-jobs queue. The worker emails
  the customer body to every active production user who has not opted out of product updates.
  **It cannot be undone.** A second publish of the same release is deduplicated on the release
  id, but nothing recalls mail that has gone out.
- **Component tags.** It tags each system in the release at the head recorded for its section,
  and writes the Components block into the published body.
- **Production feed.** It writes the production feed. A separate run rebuilds the pre-production
  feed.

Give the human:
- the edit link and the checklist result;
- one sentence on what publishing does, for example: "Publishing v1.2.0 emails every active
  production user (last time: N recipients in M organisations) and cannot be recalled."

Then wait. Publish yourself only if the human tells you in plain words to publish that tag, and
then only with `gh release edit <tag> --repo <hub> --draft=false`, with no other flag. Never
dispatch the publish workflow manually with `dry_run=false`.

A dry run of the publish workflow cannot see a draft, because the job token cannot read drafts.
The workflow's notes say a dry run needs the release published as a **pre-release**. That changes
the release's state on GitHub. Ask before doing it, and only dispatch against `dev` with
`dry_run=true`. The local email preview in `release-artifacts.md` covers the same ground with no
state change, so prefer it.

## Post-publish checks (read-only)

| Check | How | Pass |
|---|---|---|
| Publish workflow | `gh run list --repo <hub> --workflow <publish workflow> --limit 3`, then `gh run view <id>` | `resolve`, `enqueue`, `tag-components` and `publish-feed` all green. The summary shows the sent message id |
| Release state | `gh release view <tag> --repo <hub> --json isDraft,url,tagName` | not a draft; URL is `…/releases/tag/<tag>`, no longer `untagged-…`; the Components block is in the body |
| Component tags | `gh api repos/<repo>/git/ref/tags/<system>-<version>` per system in the release | each exists, at the head recorded for its section |
| Feed | `curl -s https://<prod web host>/releases/index.json` and `/releases/<tag>.json` | the new tag listed first; video fields present if the release has a video |
| Pre-production feed | the feed workflow's run triggered by the publish | green; lists the tag once its PRs are on the pre-production branch |
| Broadcast delivered | the worker's log group named in `releases.md`, filtered on its product-update prefix, from the publish time onward | a `dispatch <id> SENT … to N recipient(s)` line. N matches the expected audience order of magnitude. No error or `already-dispatched` line |
| Dispatch record | the profile's read-only production query path, if a count is needed | the dispatch row is `SENT` with `sentCount` = N |
| Email | ask the human, or an internal recipient, whether the email arrived. Compare it with the preview | subject and body match the preview. The poster renders and links to the video |

A failure in one job does not undo the others, because the three jobs are independent:
- **Feed failed:** a dry-run feed dispatch shows the fix. A real re-run needs approval.
- **Tags failed:** the job's plan table names the conflict. Never move an existing tag.
- **Enqueue failed:** the email has not gone out. Report it, and let the human decide whether to
  re-run.

## Close out

- Move the release ticket to the tracker's done status once the post-publish checks pass, or to
  acceptance if the workspace keeps a human acceptance step (the profile says which). Run the
  `ticket-matrix` skill.
- Ask whether the feature tickets in the release move to done.
- Go to `outputs.md`.
