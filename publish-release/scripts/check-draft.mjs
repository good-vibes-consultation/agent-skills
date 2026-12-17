#!/usr/bin/env node
/**
 * check-draft.mjs: read-only pre-publish checklist for a release hub's draft.
 *
 *   node check-draft.mjs --repo <owner/name> [--tag vX.Y.Z] [--target main] [--probe]
 *     [--video-block release-video] [--waive-video "<who, why>"] [--json]
 *   node check-draft.mjs --releases-file <releases.json> ...   (offline: the REST list, an array)
 *
 * Reads the hub's releases with `gh api` (whoever is signed in; contents: write is
 * needed to see drafts) and checks the one open version draft:
 *   - exactly one draft whose tag is strict semver vX.Y.Z, higher than the last published
 *   - no near-miss version tags (v1.3, 1.3.0, v1.3.0-rc1) the generator would not see
 *   - the title starts with "<tag>: ", the target branch is the expected one
 *   - every hash-guarded marker block intact (<!-- NAME:start --> ... <!-- NAME:end sha256=... -->,
 *     hash = sha-256 of the trimmed content, CRLF read as LF), no unpaired marker
 *   - no "Needs attention" line left by the generator
 *   - the release-video block present, its state line naming this tag with https video and
 *     poster URLs (--probe: both answer 200); a missing video blocks unless --waive-video
 * and prints the customer item headlines and the draft's edit link. It never writes.
 * Exit 0: no blocker. Exit 1: at least one blocker. Exit 2: usage or read error.
 */
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { parseArgs } from 'node:util';

const STRICT = /^v(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$/;
const NEAR_MISS = /^v?\d+(\.\d+){1,2}([-.+].*)?$/;
const PREVIEW = /^(dev-v|branch-|retro-)/;

const { values } = parseArgs({
  options: {
    repo: { type: 'string' },
    'releases-file': { type: 'string' },
    tag: { type: 'string' },
    target: { type: 'string' },
    probe: { type: 'boolean', default: false },
    'video-block': { type: 'string', default: 'release-video' },
    'waive-video': { type: 'string' },
    json: { type: 'boolean', default: false },
    help: { type: 'boolean', short: 'h', default: false },
  },
});

if (values.help || (!values.repo && !values['releases-file'])) {
  process.stderr.write(readFileSync(new URL(import.meta.url), 'utf8').split('*/')[0].replace(/^\/\*\*?|^ \* ?/gm, ''));
  process.exit(values.help ? 0 : 2);
}

const parse = (tag) => {
  const m = STRICT.exec(tag ?? '');
  return m ? [Number(m[1]), Number(m[2]), Number(m[3])] : null;
};
const cmp = (a, b) => a[0] - b[0] || a[1] - b[1] || a[2] - b[2];
const sha256 = (text) => createHash('sha256').update(text.replace(/\r\n/g, '\n').trim(), 'utf8').digest('hex');
const escape = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

function readReleases() {
  if (values['releases-file']) return JSON.parse(readFileSync(values['releases-file'], 'utf8')).flat();
  const out = execFileSync('gh', ['api', '--paginate', '--slurp', `repos/${values.repo}/releases?per_page=100`], {
    encoding: 'utf8',
    stdio: ['ignore', 'pipe', 'pipe'],
    maxBuffer: 64 * 1024 * 1024,
  });
  return JSON.parse(out).flat();
}

const rows = [];
const add = (level, check, detail) => rows.push({ level, check, detail });

let releases;
try {
  releases = readReleases();
} catch (error) {
  process.stderr.write(`could not read releases: ${error.stderr?.toString() || error.message}\n`);
  process.exit(2);
}

const drafts = releases.filter((r) => r.draft);
const versionDrafts = drafts.filter((r) => STRICT.test(r.tag_name));
const published = releases
  .filter((r) => !r.draft && !r.prerelease && parse(r.tag_name))
  .sort((a, b) => cmp(parse(a.tag_name), parse(b.tag_name)));
const latest = published.at(-1) ?? null;

for (const r of drafts) {
  if (!STRICT.test(r.tag_name) && !PREVIEW.test(r.tag_name) && NEAR_MISS.test(r.tag_name)) {
    add('BLOCK', 'near-miss version tag', `draft "${r.tag_name}" (id ${r.id}) is not strict vX.Y.Z: the generator cannot see it and the publish hook refuses it`);
  }
}
const previews = drafts.filter((r) => PREVIEW.test(r.tag_name));
if (previews.length) add('INFO', 'preview drafts', previews.map((r) => r.tag_name).join(', ') + ' (deleting any needs approval)');

let draft = null;
if (values.tag) {
  draft = versionDrafts.find((r) => r.tag_name === values.tag) ?? null;
  if (!draft) add('BLOCK', 'open draft', `no draft with tag ${values.tag}`);
}
if (versionDrafts.length !== 1) {
  add('BLOCK', 'one open version draft', `found ${versionDrafts.length}: ${versionDrafts.map((r) => r.tag_name).join(', ') || 'none'}`);
}
if (!draft && !values.tag && versionDrafts.length === 1) draft = versionDrafts[0];

const result = { repo: values.repo ?? values['releases-file'], tag: draft?.tag_name ?? null, latestPublished: latest?.tag_name ?? null, rows, items: [] };

if (draft) {
  const tag = draft.tag_name;
  const body = draft.body ?? '';
  result.editUrl = (draft.html_url ?? '').replace('/releases/tag/', '/releases/edit/');
  result.id = draft.id;

  if (latest && cmp(parse(tag), parse(latest.tag_name)) <= 0) {
    add('BLOCK', 'version above last published', `${tag} is not above ${latest.tag_name}`);
  } else {
    add('PASS', 'version above last published', `${tag} > ${latest?.tag_name ?? '(none published)'}`);
  }
  if (!(draft.name ?? '').startsWith(`${tag}: `)) add('WARN', 'title', `title "${draft.name}" does not start with "${tag}: "`);
  else add('PASS', 'title', draft.name);
  if (values.target && draft.target_commitish !== values.target) {
    add('WARN', 'target', `target is ${draft.target_commitish}, expected ${values.target}`);
  }
  if ((draft.html_url ?? '').includes('/untagged-')) add('INFO', 'draft URL', 'untagged-… URL: normal for a draft until it is published');

  // Hash-guarded blocks, any writer: <!-- NAME:start --> ... <!-- NAME:end sha256=<hex> -->
  const block = /<!-- ([a-z][a-z0-9:-]*?):start -->([\s\S]*?)<!-- \1:end sha256=([0-9a-f]{64}) -->/g;
  const found = new Map();
  for (const m of body.matchAll(block)) {
    const intact = sha256(m[2]) === m[3];
    found.set(m[1], { content: m[2], intact });
    add(intact ? 'PASS' : 'WARN', `block ${m[1]}`, intact ? 'intact' : 'edited inside the markers: the next generator run appends a fresh block; settle before publishing');
  }
  const starts = [...body.matchAll(/<!-- ([a-z][a-z0-9:-]*?):start -->/g)].map((m) => m[1]);
  const ends = [...body.matchAll(/<!-- ([a-z][a-z0-9:-]*?):end\b/g)].map((m) => m[1]);
  for (const name of new Set([...starts, ...ends])) {
    const s = starts.filter((n) => n === name).length;
    const e = ends.filter((n) => n === name).length;
    if (s !== e || s > 1) add('BLOCK', `markers ${name}`, `${s} start / ${e} end marker(s): unpaired or duplicated`);
  }
  const attention = body.split('\n').filter((line) => /needs attention/i.test(line));
  if (attention.length) add('BLOCK', 'needs attention', `${attention.length} line(s), e.g. "${attention[0].trim().slice(0, 140)}"`);
  else add('PASS', 'needs attention', 'none');

  // Release video
  const videoName = values['video-block'];
  const video = found.get(videoName);
  if (!video) {
    if (values['waive-video']) add('WAIVED', 'release video', `no ${videoName} block; waived: ${values['waive-video']}`);
    else add('BLOCK', 'release video', `no ${videoName} block in the draft (compose, review and publish the video, or get an explicit waiver)`);
  } else {
    const state = new RegExp(`^<!-- ${escape(videoName)}:state (.*) -->$`, 'm').exec(video.content.replace(/\r\n/g, '\n'));
    let record = null;
    try {
      record = state ? JSON.parse(state[1]) : null;
    } catch {
      record = null;
    }
    const https = (u) => typeof u === 'string' && u.startsWith('https://');
    if (!record) add('BLOCK', 'release video', 'block has no readable state line: the email cannot show it');
    else if (record.tag !== tag) add('BLOCK', 'release video', `block is for ${record.tag}, draft is ${tag}`);
    else if (!https(record.url) || !https(record.posterUrl)) add('BLOCK', 'release video', 'video or poster URL missing or not https');
    else {
      add('PASS', 'release video', `${record.durationSec ?? '?'} s, ${record.clips?.length ?? 0} clips, poster ${record.posterUrl}`);
      result.video = { url: record.url, posterUrl: record.posterUrl, durationSec: record.durationSec };
      if (values.probe) {
        for (const [label, url] of [['poster', record.posterUrl], ['video', record.url]]) {
          let status = 'error';
          try {
            status = (await fetch(url, { method: 'HEAD', redirect: 'follow' })).status;
          } catch (error) {
            status = error.message;
          }
          add(status === 200 ? 'PASS' : 'BLOCK', `release video ${label} reachable`, `${status} ${url}`);
        }
      }
    }
  }

  // Customer item headlines: what the email lists (team-only blocks and appendices dropped).
  const customer = body
    .replace(/<!-- (guide-changes|release-components):start -->[\s\S]*?<!-- \1:end[^>]*-->/g, '')
    .replace(/<details\b[\s\S]*?<\/details\s*>/gi, '')
    .replace(/<!--[\s\S]*?-->/g, '');
  result.items = [...customer.matchAll(/^#{2,3}[ \t]+(.+?)[ \t]*$/gm)].map((m) => m[1]);
  add(result.items.length ? 'INFO' : 'BLOCK', 'customer items', `${result.items.length} headline(s)`);
  if (found.has('guide-changes')) add('INFO', 'guide-changes block', 'present; team-only, stripped from the email and feed');
}

const blockers = rows.filter((r) => r.level === 'BLOCK').length;
result.blockers = blockers;

if (values.json) {
  process.stdout.write(`${JSON.stringify(result, null, 2)}\n`);
} else {
  const lines = [`Draft ${result.tag ?? '(none)'} in ${result.repo}; last published ${result.latestPublished ?? '(none)'}`];
  if (result.editUrl) lines.push(`Edit: ${result.editUrl}`);
  lines.push('', '| Level | Check | Detail |', '| --- | --- | --- |');
  for (const r of rows) lines.push(`| ${r.level} | ${r.check} | ${r.detail.replace(/\|/g, '\\|')} |`);
  if (result.items.length) lines.push('', 'Customer items:', ...result.items.map((t, i) => `${i + 1}. ${t}`));
  lines.push('', blockers ? `BLOCKED: ${blockers} blocker(s). Do not publish.` : 'No blockers. Publishing is the human\'s call.');
  process.stdout.write(`${lines.join('\n')}\n`);
}
process.exit(blockers ? 1 : 0);
