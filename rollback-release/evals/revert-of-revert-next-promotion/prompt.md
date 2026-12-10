---
tags: [rollback-release]
max_turns: 30
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill]
---

we reverted the december promotion on production last week with git revert -m 1 on the merge commit. the fix is now on development and uat. if i just open the usual uat to production promotion PR, will everything come back?
