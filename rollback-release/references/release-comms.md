# Release notes, emails, feeds and published content

Code can be rolled back; what people have already read cannot. Decide each item with the human
(the profile names who approves customer communications).

## Before anything was published

If the release notes are still a draft, the simplest move is to leave them unpublished: edit out
the rolled-back items, or hold the draft until the fix ships. Check the draft is not overwritten
by the next automated run (generators often rewrite their own block on every deploy).

A revert PR is itself a deploy: pipelines that announce production deploys to a release hub will
announce the revert range too, and re-running an old run announces the old range again. Look at
the open draft after the rollback and remove anything that describes the reverted range twice or
announces work that is no longer live.

## After the notes were published

| Item | Options | Notes |
|---|---|---|
| Published GitHub Release | Edit the body (mark items as withdrawn); or convert back to draft with `gh release edit <tag> --draft` | Converting to draft hides it but keeps the tag; component tags made by a publish hook stay and must not be retagged by hand |
| Broadcast email | Cannot be unsent. Send a follow-up notice only if customers would act on the withdrawn item | Any send is a message on the user's behalf: draft it, get approval of the exact text and audience |
| Release feed or changelog page | Rebuild it after editing or unpublishing the release | A feed that lists a release because its PRs are merged into the branch still lists it after a revert (the PRs stay merged); unpublishing the release is what removes it |
| In-app banner / "what's new" | Follows the feed | Check the banner key so users do not see it again for a changed release |

## Guide and documentation content

- Content published per build version (for example `/guide/<app version>/`) lets an old build
  read its own copy. If that copy was never published, the old build shows missing content;
  either publish it for the old commit (the content workflow usually takes `environment` and
  `commit` inputs) or accept and say it.
- A "current version" pointer read by other services (an API that reads the guide index) keeps
  pointing at the new content until it is republished for the old commit.
- Release videos and other assets published by hash are not deleted by a rollback; they become
  unreferenced once the notes are edited.
