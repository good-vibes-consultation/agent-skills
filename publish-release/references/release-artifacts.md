# Phases 6 and 7: Release artifacts and the pre-publish checklist

The product release is a **draft** in the release hub, the repo `releases.md` names. A generator
writes the draft, a human edits it, and publishing it turns it into the email, the feed and the
component tags. This phase gets every artifact into the draft and checks it. Reading is free.
Every write to the draft or to a production store needs the human's go-ahead for that write.

Exact names (repo, workflows, scripts, marker names, studio commands, buckets) are in
`releases.md`. The mechanics below are why the order matters.

## 1. How the draft is produced

- After each successful production deploy, the app repo's announce job dispatches an event to the
  hub. The event carries the system, repo, base and head SHAs, and the deploy time. The hub's
  draft workflow validates it and calls the shared generator, which drafts **that system's
  section** of the single open draft from the deployed range. One system's run never rewrites
  another system's section.
- **Runs that write the draft queue in one concurrency group.** GitHub keeps one pending run per
  group. If a third deploy arrives while one run is going and one is waiting, the waiting one is
  cancelled. After a multi-repo release, check that every deployed system has a successful draft
  run (`gh run list --repo <hub> --workflow <draft workflow>`). Ask before re-dispatching a
  cancelled one with the same payload.
- **The draft's version** is a strict `vX.Y.Z`:
  - With no open draft, it is the last published version bumped by the item kinds: any feature
    bumps minor, otherwise patch.
  - The generator only ever raises an open draft's version. A feature lifts a patch draft to the
    minor version, and a version a human raised (a major bump) is never lowered.
- **The title is rewritten on every generator run** to `<tag>: <generated title>`. Edit the title
  only after the last deploy of the release has drafted.
- **Blocks.** The generator owns hash-guarded marker blocks: one release block (intro and title)
  and one block per system. Write approver edits **outside** the blocks. If someone edits inside
  a block, the next run keeps the edited block and appends a fresh one under a "Needs attention"
  notice. Other blocks are owned by their own writers: the guide-changes block, the release-video
  block, and the Components block written at publish time.

## 2. Review the draft

Fetch it read-only: `gh api repos/<hub>/releases --paginate`, then pick the draft whose
`tag_name` is a strict `vX.Y.Z`. Save the body to the scratchpad. Then check:

- **Customer items.** Every customer-facing change in the release has an item, and nothing that
  did not ship has one. Cross-check against phase 1's PR inventory. Read each system's collapsed
  "Sources … (for the approver)" appendix: it lists the source PRs per item and the excluded PRs
  with reasons. A PR excluded as "needs a companion change", whose companion shipped in another
  system, is a generator miss. Raise it.
- **Point of view.** Items describe what an operator can now do or no longer suffers. Items that
  only matter to the API, internal names and ticket ids do not belong. The profile lists the
  release's style rules.
- **Team-only content.** The guide-changes block, the Components block, the `<details>`
  appendices and every marker or state comment are stripped from the customer email and feed. The
  hub's builder does that. You never need to delete them, and you never surface guide changes,
  manifest changelogs or per-workflow videos to customers. The release video is the only video
  in the email.
- **Preview the email exactly.** Run the hub's own message builder on a local copy, with the
  draft flag cleared, so it treats the copy as publishable. Nothing is sent:

  ```bash
  mkdir -p <scratchpad>/hub && git -C <hub clone> archive origin/main scripts | tar -x -C <scratchpad>/hub
  gh api repos/<hub>/releases/<draft id> --jq '{id, tag_name, name, body, draft: false, prerelease: false}' > <scratchpad>/release.json
  node <scratchpad>/hub/scripts/<broadcast builder> --release <scratchpad>/release.json \
    --trigger dispatch --environment dev --dry-run \
    | jq -r '.message.MessageBody | fromjson | .title, "", .body' > <scratchpad>/email-preview.md
  ```

  Show the human the subject (the release title, which carries the tag) and the body. The builder
  is the source of truth: it must stay byte-identical to the worker's own message.

## 3. The version tag on the draft

The draft already has a `tag_name` (`vX.Y.Z`) and a target branch (the profile names it, e.g.
`main`). Its page URL reads `…/releases/tag/untagged-<hash>` until it is published. That is
normal for a GitHub draft and does not mean the tag is missing.

Does setting the tag break the next deploy's draft run? **No, as long as the tag is a strict
`vX.Y.Z`.** Both writers find the draft by `tag_name` in the release *list*, not through the tag
endpoint, because a draft has no git tag:
- the generator's open-draft lookup filters drafts whose `tag_name` matches the strict semver
  pattern;
- the release-video script's `read` and `write` filter the list by `tag_name === tag`.

The profile names the files and the pinned generator tag. Re-read them when the pin changes.
What does break it:

| Change | Effect |
|---|---|
| A non-strict tag (`v1.3`, `1.3.0`, `v1.3.0-rc1`, a leading zero) | The generator no longer sees the draft and creates a second one. Edits on the first are orphaned, and the publish hook refuses the tag. |
| A second strict-semver draft | Every later draft run fails: there must be at most one open version draft. |
| Lowering the version below what the items need | The next run renames the draft upward. That is harmless, but anything keyed to the old tag (a composed release video) no longer matches. |
| A version that is already published | The run fails until it is resolved by hand. |
| Creating the git tag yourself before publishing | Never do this. The publish workflow runs as it exists **at the tag's commit**. A hand-made tag on an old commit runs an old hook or none. Let GitHub create the tag at the target when the human publishes. |

To raise the version (a major release, for example), ask the human. Then edit only the tag:
`gh release edit <current tag> --repo <hub> --tag vX.Y.Z`. Do not pass `--draft=false`. Re-run
`check-draft.mjs` afterwards.

## 4. The release video

A release can carry one walkthrough video composed from the release's items. The profile gives
the studio commands, prerequisites and buckets. Order matters, because the video is bound to the
draft's items through a release hash. If an item changes after composing, the studio's publish
step refuses to run:

1. **Wait for the last deploy of the release to draft**, and settle the items with the human.
2. **Compose locally** with the studio's release command, using the local model provider the
   profile names. It never falls back to a hosted model. It needs:
   - the guide index of the release's web version (the web section's head, first 12 hex);
   - the workflow renders by hash in a store.

   It writes into the studio's local release folder. Nothing is published.
3. **Review.** Run the studio's review command and show the human the video. The human approves.
   The publish step refuses to run without a passing QC record and a review mark for the same
   release hash.
4. **Publish the video (ask first).** The studio's publish command for the release, to the
   production store:
   - It uploads the video, poster, captions and clips under the release's guide path. It never
     overwrites, and it refuses a tag already published at another hash.
   - It then runs the hub's release-video script, which reads the draft and writes the
     release-video block between its markers, right after the release block.
   - The write is refused if the draft changed since the read, if the draft is already published,
     or if someone edited the block by hand.
   - Run `--dry-run` first. When publishing to a second environment, skip the block there
     (the profile names the flag), because the block's URLs belong to the environment that wrote
     it.
5. **Verify.** The block's poster and video URLs answer 200 (`check-draft.mjs --probe`). In the
   email preview, the block becomes the poster linking to the video, plus a text link.

If the release goes out without a video, the human must say so explicitly. Record the waiver in
the release report. A release without the block is mailed exactly as before.

## 5. Guide videos and renders

The in-app guide is published per environment after each web deploy. It writes a versioned index
and a `current.json` pointer, and it links videos by render hash from that environment's own
store:
- Check `https://<web host>/guide/current.json`. It must equal the deployed web version.
- The index must list the expected pages. Every video in it must have its render answer 200.
- If production publishes carry no render hashes, the production index lists no videos.
  Production renders also need their own upload to the production store. `releases.md` says
  whether this is still true and how to fix it. Both steps (upload a render, dispatch a
  non-dry-run guide publish) are writes to production and need the human's go-ahead.
- Every guide PR's renders were reviewed by the human before merge. Link that review page in the
  release report rather than rebuilding it.

## 6. Feed

The feed for production is written by the publish workflow. A separate feed workflow rebuilds
each environment's feed after a web deploy, and lists a release only once every PR it names is
merged into that environment's branch. Before publishing, the production feed lists the previous
version. That is correct. A dry-run dispatch of the feed workflow prints what it would write and
is safe to run.

## 7. Pre-publish checklist (blocks publishing)

Run:

```bash
node <skills root>/publish-release/scripts/check-draft.mjs --repo <hub> --target <draft target> --probe
```

and add the manual rows. Publishing is blocked until every row passes or the human waives it by
name:

| # | Check | Source |
|---|---|---|
| 1 | Every system in the release is deployed and verified in production | phase 4 |
| 2 | Every deployed system has a successful draft run for its production head | hub runs |
| 3 | Exactly one open strict-semver draft, version > last published, title starts with the tag | script |
| 4 | No near-miss version tags (invisible to the generator) | script |
| 5 | Generator blocks intact, no "Needs attention" line, no unpaired marker | script |
| 6 | **Release video block present, poster and video answer 200**, unless the human waived it | script (`--waive-video` records the waiver) |
| 7 | Items reviewed against the PR inventory; email preview shown to the human | section 2 |
| 8 | Guide `current.json` in production equals the deployed web version; renders the index lists answer 200 | section 5 |
| 9 | Identity gate closed: 0 rows to fix, or deferred rows named | phase 5 |
| 10 | Stale preview drafts (`dev-v…`, `branch-…`) listed; deleting any of them needs approval | script |

Give the human the checklist and the draft's edit link. The script prints it: the draft's
`html_url` with `/releases/tag/` replaced by `/releases/edit/`. Then go on to `publish.md`.
