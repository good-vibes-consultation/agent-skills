#!/usr/bin/env node
// Render the Ticket Matrix artifact page from matrix.json.
// usage: node render.mjs <matrix.json> [session-key]  > ticket-matrix.html
// With a session key, only that session's rows are listed; other sessions'
// rows that still have an unresolved PR appear in a second, smaller table.
import { readFileSync } from "node:fs";

const [file, requestedSessionKey] = process.argv.slice(2);
if (!file) {
  console.error("usage: render.mjs <matrix.json> [session-key]");
  process.exit(2);
}
const data = JSON.parse(readFileSync(file, "utf8"));
const rows = data.rows ?? [];
const sessions = data.sessions ?? {};
// One matrix per conversation: the page lists the requested session's rows,
// plus rows from earlier sessions whose PR is still unresolved (carried over).
const sessionKey = requestedSessionKey;
const showSession = !sessionKey;

const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

const statusClass = (s) => {
  const v = String(s ?? "").toLowerCase();
  if (v === "done" || v === "accepted") return "good";
  if (v === "acceptance testing" || v === "in review") return "info";
  if (v === "in progress") return "warn";
  if (v === "archived") return "muted";
  return "neutral";
};
const prClass = (s) => {
  const v = String(s ?? "").toLowerCase();
  if (v === "merged") return "good";
  if (v === "open") return "info";
  if (v === "draft") return "neutral";
  if (v === "checks failing") return "bad";
  if (v === "closed") return "muted";
  return "empty";
};
const chip = (text, cls) => (text ? `<span class="chip ${cls}">${esc(text)}</span>` : `<span class="chip empty">—</span>`);
const prCell = (r) => {
  if (!r.pr) return `<span class="empty">—</span>`;
  const m = String(r.pr).match(/\/pull\/(\d+)/);
  const label = m ? `#${m[1]}` : "PR";
  return `<a href="${esc(r.pr)}">${esc(label)}</a>`;
};
const ticketCell = (r) =>
  r.url ? `<a href="${esc(r.url)}"><b>${esc(r.id)}</b></a>` : `<b>${esc(r.id || "(not created)")}</b>`;
const blockersCell = (r) => {
  const b = r.blockers ?? [];
  if (!b.length) return `<span class="empty">none</span>`;
  return b
    .map((x) => {
      const t = x.url ? `<a href="${esc(x.url)}">${esc(x.id)}</a>` : esc(x.id);
      return x.resolved ? `<s>${t}</s>` : t;
    })
    .join(", ");
};
const flag = (r) => (r.needsDirection ? `<span class="chip bad">needs direction</span>` : "");
const fmt = (iso) => {
  if (!iso) return "";
  const d = new Date(iso);
  return isNaN(d) ? esc(iso) : d.toISOString().slice(0, 16).replace("T", " ") + "Z";
};

const table = (list) => `
<div class="tbl"><table>
<thead><tr><th>Ticket</th>${showSession ? "<th>Session</th>" : ""}<th>Title</th><th>Status</th><th>Description</th><th>Blockers</th><th>PR</th><th>PR status</th><th>Updated</th></tr></thead>
<tbody>
${list
  .map(
    (r) => `<tr>
<td class="nw">${ticketCell(r)}</td>${showSession ? `<td class="nw mono">${esc(r.session ?? "")}</td>` : ""}
<td>${esc(r.title)} ${flag(r)}</td>
<td class="nw">${chip(r.status, statusClass(r.status))}</td>
<td class="desc">${esc(r.description)}</td>
<td>${blockersCell(r)}</td>
<td class="nw">${prCell(r)}</td>
<td class="nw">${chip(r.prStatus, prClass(r.prStatus))}</td>
<td class="nw mono">${fmt(r.updatedAt)}</td>
</tr>`
  )
  .join("\n")}
</tbody></table></div>`;

// Rows needing attention first: open review, then queued work, then work awaiting manual testing,
// then finished. Unknown statuses sort just before the finished ones. Ties keep file order.
const STATUS_ORDER = ["In Review", "In progress", "Planned", "Backlog", "Scoped", "Acceptance Testing", "Accepted", "Done", "Archived"];
const rank = (s) => {
  const i = STATUS_ORDER.indexOf(s || "Scoped");
  return i === -1 ? STATUS_ORDER.indexOf("Accepted") - 0.5 : i;
};
const byStatus = (list) => list.map((r, i) => [r, i]).sort((a, b) => rank(a[0].status) - rank(b[0].status) || a[1] - b[1]).map(([r]) => r);
const mine = byStatus(sessionKey ? rows.filter((r) => r.session === sessionKey) : rows);
const carried = byStatus(sessionKey
  ? rows.filter((r) => r.session !== sessionKey && r.pr && !["Merged", "Closed"].includes(r.prStatus))
  : []);
const counts = (list) => {
  const c = {};
  for (const r of list) c[r.status || "Scoped"] = (c[r.status || "Scoped"] || 0) + 1;
  return Object.entries(c)
    .sort((a, b) => rank(a[0]) - rank(b[0]))
    .map(([k, v]) => `<span class="stat"><b>${v}</b> ${esc(k)}</span>`)
    .join("");
};
const started = sessionKey && sessions[sessionKey]?.startedAt ? fmt(sessions[sessionKey].startedAt) : "";
const generated = fmt(new Date().toISOString());

process.stdout.write(`<title>Ticket Matrix</title>
<style>
/* Layout: one wide table, phone width scrolls the table only. */
:root{--bg:#f5f7f9;--surface:#fff;--fg:#182230;--muted:#5b6b7a;--line:#d7dee5;--accent:#0f766e;
 --good:#1f7a3e;--good-soft:#dff3e6;--info:#1d4ed8;--info-soft:#dfe8fd;--warn:#b45309;--warn-soft:#fdeedb;--bad:#b42318;--bad-soft:#fde3e1;--neutral:#334155;--neutral-soft:#e6ebf1;
 --mono:"IBM Plex Mono",ui-monospace,SFMono-Regular,Menlo,monospace;--body:"IBM Plex Sans","Segoe UI",system-ui,sans-serif}
@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){--bg:#0f151b;--surface:#161e26;--fg:#e4eaf0;--muted:#97a6b4;--line:#273340;--accent:#2fd0bb;
 --good:#5fcf87;--good-soft:#143021;--info:#8db1ff;--info-soft:#172a52;--warn:#f0a44a;--warn-soft:#3a2a12;--bad:#f08a80;--bad-soft:#3d1a17;--neutral:#c3ccd6;--neutral-soft:#263140;color-scheme:dark}}
:root[data-theme="dark"]{--bg:#0f151b;--surface:#161e26;--fg:#e4eaf0;--muted:#97a6b4;--line:#273340;--accent:#2fd0bb;
 --good:#5fcf87;--good-soft:#143021;--info:#8db1ff;--info-soft:#172a52;--warn:#f0a44a;--warn-soft:#3a2a12;--bad:#f08a80;--bad-soft:#3d1a17;--neutral:#c3ccd6;--neutral-soft:#263140;color-scheme:dark}
*{box-sizing:border-box}body{background:var(--bg);color:var(--fg);font-family:var(--body);font-size:15px;line-height:1.5;padding-inline:16px;padding-block:28px 40px}
main{max-width:1280px;margin:0 auto}h1{font-size:28px;margin:0 0 4px;letter-spacing:-.01em}h2{font-size:17px;margin:28px 0 8px}
.meta{color:var(--muted);font-size:13.5px;font-family:var(--mono);margin:0 0 16px}
.stats{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 18px}.stat{background:var(--surface);border:1px solid var(--line);border-radius:999px;padding:3px 12px;font-size:13px}
.tbl{overflow-x:auto;border:1px solid var(--line);border-radius:6px;background:var(--surface)}table{border-collapse:collapse;width:100%;min-width:980px;font-size:14px}
th,td{text-align:left;vertical-align:top;padding:9px 11px;border-bottom:1px solid var(--line)}th{font-family:var(--mono);font-size:11.5px;letter-spacing:.06em;text-transform:uppercase;color:var(--muted);font-weight:500}
tr:last-child td{border-bottom:0}td.nw{white-space:nowrap}td.desc{min-width:260px;max-width:460px;color:var(--muted)}td.mono{font-family:var(--mono);font-size:12.5px;color:var(--muted)}
a{color:var(--accent)}.empty{color:var(--muted)}s{color:var(--muted)}
.chip{display:inline-block;font-family:var(--mono);font-size:11px;letter-spacing:.04em;padding:2px 8px;border-radius:999px;white-space:nowrap}
.chip.good{background:var(--good-soft);color:var(--good)}.chip.info{background:var(--info-soft);color:var(--info)}.chip.warn{background:var(--warn-soft);color:var(--warn)}
.chip.bad{background:var(--bad-soft);color:var(--bad)}.chip.neutral{background:var(--neutral-soft);color:var(--neutral)}.chip.muted{background:var(--neutral-soft);color:var(--muted)}.chip.empty{background:transparent;color:var(--muted)}
.legend{color:var(--muted);font-size:13px;margin:16px 0 0;max-width:80ch}
</style>
<main>
<h1>Ticket Matrix</h1>
<p class="meta">${sessionKey ? `session ${esc(sessionKey)}${started ? " · started " + started : ""} · ` : `all sessions (${Object.keys(sessions).length}) · `}rendered ${generated} · ${mine.length} ticket${mine.length === 1 ? "" : "s"}</p>
<div class="stats">${counts(mine)}</div>
${mine.length ? table(mine) : `<p class="empty">No tickets recorded for this session yet.</p>`}
${carried.length ? `<h2>Carried from earlier sessions (PR still open)</h2>${table(carried)}` : ""}
<p class="legend">PR opened moves a ticket to <b>In Review</b>; PR merged moves it to <b>Acceptance Testing</b> for manual testing in a lower environment; a PR closed without merging leaves the status unchanged and flags the row <b>needs direction</b>. PR and PR status stay empty while a ticket is Scoped, Backlog or Planned.</p>
</main>
`);
