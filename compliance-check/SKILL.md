---
name: compliance-check
description: Run a security and compliance audit on changed code. Use when the user says "compliance check", "security audit", "check for vulnerabilities", or before shipping any auth, billing, or data feature. Covers OWASP Top 10, PII handling, dependency hygiene, and payment security where applicable.
tools: Bash, Read, Agent
---


> Host notes (Claude Code vs Codex tool names, artifact and scratchpad fallbacks): `<skills root>/_shared/hosts.md`.

# Compliance Check

Audit code changes for security vulnerabilities, data handling issues, and compliance risks.

## Step 1: Determine scope

```bash
# Default: changes on current branch vs main
git diff main...HEAD --name-only 2>/dev/null || git status --short
```

If the user specifies a module or path, scope the review there. Otherwise audit all changed files.

Also read `CLAUDE.md` for any project-specific compliance requirements (SOC2, HIPAA, PCI, GDPR callouts).

## Step 2: OWASP Top 10 Checks

### A01 — Broken Access Control
- New routes/endpoints missing auth guards or role checks
- Resources fetched without ownership validation (user A accessing user B's data by ID)
- Admin-only actions accessible without privilege check

```bash
# Find new route handlers without auth middleware (adapt pattern to framework)
git diff main...HEAD -- '*.ts' '*.js' '*.py' | grep "^+.*async\|^+.*router\.\|^+.*@Get\|^+.*@Post" | grep -v "auth\|guard\|middleware\|protect"
```

### A02 — Cryptographic Failures
- Sensitive data stored in plaintext (passwords, tokens, PII)
- Secrets or API keys hardcoded in source

```bash
git diff main...HEAD | grep "^+" | grep -iE "password\s*=\s*['\"][^'\"]+['\"]|api_key\s*=\s*['\"]|secret\s*=\s*['\"][^'\"]{8}"
```

### A03 — Injection
- SQL string concatenation with user input (use parameterised queries / ORM only)
- Shell commands built from user-controlled values
- `eval()` or dynamic `require()/import()` with user input

### A05 — Security Misconfiguration
- `CORS origin: '*'` added
- Debug routes or admin endpoints without auth
- New env vars with no documentation

### A06 — Vulnerable Components
```bash
npm audit --audit-level=high 2>&1 | tail -20
```

### A07 — Authentication Failures
- JWT or session validation bypassed
- Tokens not invalidated on logout
- Password reset without rate limiting

### A09 — Logging Failures
- Errors silently swallowed with no logging
- Sensitive data (passwords, tokens, PII) appearing in log statements

```bash
git diff main...HEAD | grep "^+.*console\.\|^+.*logger\.\|^+.*log(" | grep -iE "password|secret|token|card|ssn|email"
```

## Step 3: Payment / Billing Security (if applicable)

If the project uses Stripe or another payment processor:
- Webhook payloads verified with signature before processing — never trust raw payload
- Idempotency keys used for charge/subscription creation
- Secret keys never sent to the frontend
- Price/product IDs sourced from env or database — not user input
- Refund and cancel flows verify resource ownership before executing

```bash
git diff main...HEAD -- '*.ts' '*.js' | grep "webhook\|stripe\|payment" | grep "^+"
```

## Step 4: PII & Data Handling

- User PII (email, phone, name, address) not logged at info level
- No PII in URL query parameters (use POST body or headers)
- New database fields containing PII identified and noted
- Data deletion path exists or is tracked as a known gap

## Step 5: Dependency audit

```bash
# Show new dependencies introduced in this branch
git diff main...HEAD -- '*package.json' '*requirements*.txt' '*Pipfile' '*go.mod' | grep "^+" | grep -v "^+++"
```

For each new package: verify it's a known, maintained library before approving.

## Step 6: Report

```
## Compliance Check Report

**Scope**: <branch or module>
**Date**: <today>

### 🔴 Critical (must fix before shipping)
- <file:line> — <vulnerability> — <remediation>

### 🟡 High (fix soon)
- <file:line> — <issue> — <remediation>

### 🟢 Low / Informational
- <observation>

### ✅ Checks Passed
- <list of checks that came back clean>

### Known Gaps (accepted risk or tracked elsewhere)
- <gap> — <reason accepted>

### Verdict
CLEAR / NEEDS REMEDIATION / BLOCKED
```

Flag any Critical finding before marking the check complete — do not pass until it is resolved or explicitly accepted by the user.
