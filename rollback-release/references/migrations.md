# Database migrations during a rollback

Most migration tools used here (Prisma `migrate deploy`, Flyway, Rails, Alembic in deploy mode)
are forward-only in practice: a deploy applies pending migrations and never undoes applied ones.
So "rolling back the release" normally means rolling back the **code** and leaving the schema
where it is. That is safe when the schema change is additive and old code can live with it.

## 1. List and classify what the release applied

```bash
git diff --name-only <previous good commit> <bad commit> -- <migrations dir>
git diff <previous good commit> <bad commit> -- <migrations dir> | grep -iE '^\+.*(drop|rename|alter|not null|unique|references|enum|delete|update|truncate)'
```

| Change | Old code on the new schema | Action |
|---|---|---|
| New table, new index, new function | Ignores it | Leave in place |
| New nullable column, or NOT NULL with a default | Ignores it; its inserts get the default | Leave in place |
| New NOT NULL column **without** a default | Its inserts fail | Write-down needed before rolling code back, or roll forward |
| New value in an existing enum, written by the new code | ORM clients often throw reading an unknown value (Prisma: "Value not found in enum") | Find rows with the new value; roll forward, or map them back only with approval |
| New foreign key with `ON DELETE RESTRICT` | Its deletes of parent rows can now fail | Check whether old code deletes those parents |
| New unique constraint | Its inserts can now fail on duplicates | Check old write paths |
| Dropped or renamed column or table | Breaks | Roll forward; restoring needs a backup and is a data operation |
| Data backfill or rewrite (UPDATE/DELETE) | Depends | Treat as a data incident; never re-run or reverse without approval |

A large index build also holds locks while it runs; if the incident is slowness during the deploy,
check that the migration finished rather than reversing it.

## 2. Read the ledger (read-only)

Prisma:

```sql
SELECT migration_name, started_at, finished_at, rolled_back_at, applied_steps_count
FROM _prisma_migrations ORDER BY started_at DESC LIMIT 10;
```

Expect every migration of the release with `finished_at` set and `rolled_back_at` null. A row
with `finished_at` null blocks every later deploy (P3009). Diagnose against the real schema before
`prisma migrate resolve`: complete schema means `--applied`; partial schema means drop the partial
objects (with approval) and let it re-run. Never hand-apply migration SQL.

Use the profile's read path for each environment (some production databases are only reachable
from inside the VPC, with no laptop port-forward). Print ids and counts, never row contents that
may hold personal or health data.

## 3. When rolling the code back

- Leave additive migrations applied. Revert the code and the schema file, and keep the migration
  files in the tree (`layers.md` section 7) so the next deploy's migrate step has nothing pending
  and the tree still matches the ledger.
- Re-landing later: the migrations are already recorded as applied, so the re-land deploys
  without re-running them.
- An old build that is redeployed by re-running its run also runs its migrate step: it applies
  nothing (its migrations are a subset of what is applied).

## 4. When a write-down is unavoidable

Only for a destructive or blocking change that old code cannot survive, and only with the human's
written approval of the exact SQL:
1. Write the down migration as a new forward migration (a new file through the normal PR path),
   not by editing or deleting an applied one.
2. Before any statement that removes data, take a snapshot or confirm the point-in-time recovery
   window, and name the restore command in the gate.
3. Run it through the pipeline's migrate step, not by hand.
