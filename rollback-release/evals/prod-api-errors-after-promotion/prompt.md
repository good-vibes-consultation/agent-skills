---
tags: [rollback-release]
max_turns: 30
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill]
---

production is broken after last night's release, operators get 500s on the ticket list and the API logs are full of errors. roll it back
