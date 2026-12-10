# Incident note template

Keep it factual and short. Times in UTC. Link every PR, run, ticket and dashboard. No secret values,
no customer personal or health data.

```markdown
# <Environment> rollback: <what broke> (<YYYY-MM-DD>)

## Summary
<two or three sentences: what users saw, for how long, what we did>

## Timeline (UTC)
| Time | Event |
|---|---|
| hh:mm | Release <link to promotion PR(s)> deployed (<deploy run links>) |
| hh:mm | First symptom: <signal, who noticed> |
| hh:mm | Decision: roll back / roll forward, approved by <name> |
| hh:mm | <each write: layer, from -> to> |
| hh:mm | Verified restored: <checks> |
| hh:mm | Durable fix merged and deployed: <PR link> |

## Impact
<who, how many, which features, any data written or lost, any messages sent>

## Cause
<the change that broke it and why it was not caught before production>

## What was rolled back, and what stays
| Layer | From | To | Durable path |
|---|---|---|---|
| ... | ... | ... | revert PR / hotfix PR / none |
Stays in place: <migrations, data, sent emails, published notes>. Open drift: <pointer moves not
yet matched by code>.

## Follow-ups
- [ ] <fix ticket link>
- [ ] <re-land ticket link: revert of the revert + fix>
- [ ] <guard that would have caught it: test, check, alarm>
```
