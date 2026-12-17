# Phase 9: Outputs

Three things leave this run: a Ticket Matrix row, a short release report, and memory notes.

## Ticket Matrix

Run the `ticket-matrix` skill. The release ticket's row lists every promotion PR with its state.
Each feature ticket the release shipped also gets a row, or a refreshed row if one exists. The
matrix is one artifact per conversation; the skill and its guard hook enforce that.

## Release report (artifact)

Publish one short page with the Artifact tool. Codex: write the HTML file, per
`_shared/hosts.md`. Title it `<Product> <tag> release`. Keep it to what a reader needs a week
later:

1. **Verdict line.** For example: "v1.2.0 published 2026-12-07 21:10 UTC, emailed to N
   recipients, all systems verified."
2. **Systems table.** System, version, promotion PR (link), merge commit, deploy run (link),
   migrations applied, verified (yes/partial/no).
3. **Preconditions table** from phase 1. Blockers found and how each was resolved.
4. **Identity gate.** Tenant proof method; audit rows before and after; relinks run, deferred or
   skipped, each with who approved it.
5. **Release artifacts.** Draft link; item count; release video (poster thumbnail linking to the
   video, its length) or the waiver; guide `current.json` value; feed check.
6. **Post-publish.** Publish run link, `SENT` line and recipient count, component tags, feed.
7. **Not covered.** Every check you could not run, and why.
8. **Follow-ups.** Anything to ticket. Raise them; do not create tickets without asking.

Use no client data and no screenshots of client records. Pages and counts only. If the page shows
images or video, the workspace's shared media viewer is injected automatically by the publish hook
where one is configured.

## Memory

For every trap, workaround or surprising fact this run found, write a memory note in the host's
memory store. Examples: a squash-merged promotion, a missing Environment variable, a cancelled
draft run, a gap in the video pipeline. Each note says what happened, why it matters, and how to
apply it next time. Update an existing note rather than adding a near-duplicate. Facts about the
workspace's systems that will stay true go into `releases.md` instead, as a short line in the
right section. Ask before changing a profile.
