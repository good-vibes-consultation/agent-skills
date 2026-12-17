# Phases 3 and 5: Staff and identity gates

When a release changes how staff sign in, an environment can look healthy while every staff
sign-in fails. Typical changes: a tenant check, an admin session, an identity-conflict rule. The
health check only proves the setting is present, not that it is right. Run this gate before the
promotion and again after the API deploy. Skip it only when `releases.md` says the release
touches no identity code, and record that you skipped it.

The profile names the config key (e.g. a staff SSO tenant id), the audit command and the
read-only production query path.

## 1. The tenant (or project) id is this environment's own

Each environment has its own identity project, so each needs its own tenant id. If production's
id is copied into pre-production, or the reverse, staff are refused with a "staff SSO required"
error while health still says `configured`.

Prove the value without printing it:

- **Where a real staff session's cookie can be read** (the profile says which environments allow
  it):
  1. Hash the configured value: `printf %s "$VALUE" | shasum -a 256`. Read `$VALUE` from the
     secret into a variable, never echo it.
  2. Hash the tenant claim of a staff session that signed in through SSO. The human signs in;
     you read the claim from the decoded session JWT in the browser.
  3. Equal hashes is the proof.
- **Where the session cookie is HttpOnly and the app cannot sign in before the promotion**
  (production, typically): use the audit's identity check as the proof. The read-only audit marks
  an identity `sso` only if its identity-provider tenants include the configured id. If the known
  staff SSO identities come back `sso`, the configured id is the tenant they really sign in
  through.

Config is read at cold start. If the value is changed, the functions must be recycled, by a
deploy re-run or by waiting for new instances, before a sign-in proves anything. Ask before you
re-run.

## 2. Staff identity audit (read-only)

Run the profile's audit command against the environment. It lists the staff rows whose linked
identity is not their SSO identity. Each such row's SSO sign-in is refused as an identity
conflict.

- **Where the database is reachable** (dev, uat via the bastion): run the audit directly with
  that environment's credentials, loaded into the environment, never printed.
- **Production**: the database is not reachable from a laptop. Use the profile's read-only path:
  1. Print the audit's SQL (`--print-sql`).
  2. Run it through the profile's one-off in-VPC read-only task. That task prints only ids and
     login ids to its log.
  3. Save the rows locally and run the audit with `--rows <file>`.
  4. Deregister any temporary task definition afterwards.

Report the rows as a table: email (or masked id), role, linked identity kind, expected identity,
action. Do not include PHI. Staff rows hold none, but the query must not select anything else.

## 3. Relinks: one approval per row, after the deploy that needs them

A relink is a production data change. For each row:

1. Draft a guarded statement that can change exactly that row. For example: update ... where `id
   = <row id>` and the current link equals the old identity, returning id. Expect a row count of
   1. The guard makes it a no-op if anything changed since the audit.
2. Show the human the row, the statement and the expected count. Ask with three options: **run
   it**, **defer this row** (it stays broken; record who and why in the report), or **skip
   permanently** (for example, the person has left). One approval covers one row, never a batch.
3. Run approved statements only after the deploy that introduces the check. A relink before that
   deploy does no harm, but it cannot be verified yet. Use the profile's write path for the
   environment.
4. Re-run the read-only audit. The release report needs "0 rows to fix", or the deferred rows
   listed by name.

## 4. After the API deploy

- The human signs in through staff SSO on the admin host. You verify that the admin app opens
  and its first API calls return 2xx. Read the network log in the browser pane, or ask the human
  for the result.
- If the profile lists a `report`-only mode for a new guard, check the logs for its report lines.
  Count them and quote one, with ids masked. That shows the guard sees traffic before anyone
  switches it to enforce.
