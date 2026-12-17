---
name: create-code
description: Write production code following Clean Architecture, 12-Factor App, and strict code quality standards. Use when writing new features, functions, modules, or classes. Enforces language idioms, SOLID principles, naming conventions, test co-location, and strict comment discipline. Called by complete-ticket and implement-prd as the coding execution layer.
tools: Read, Edit, Write, Bash
---


> Host notes (Claude Code vs Codex tool names, artifact and scratchpad fallbacks): `<skills root>/_shared/hosts.md`.

# Create Code

Write production-quality code. This skill governs HOW code is written — syntax,
design, naming, testing, and comments. It is the execution layer called by ticket
and PRD skills; those handle what to build, this handles how to build it correctly.

---

## Comment discipline (highest priority rule)

**Default: write no comments.**

Code must be readable on its own through good naming and structure. Comments are a
last resort, not a courtesy.

### Never write a comment that:
- Restates what the code does (`// increment counter`, `// return the user`)
- References a ticket, issue, PR, conversation, or task (`// per ABC-843`, `// as discussed`, `// per PRD`)
- Describes a refactor, fix, or change (`// previously this was X`, `// fixed bug where`)
- Could be replaced by a better name

### Only write a comment when ALL of these are true:
1. The code contains a non-obvious constraint, invariant, or side-effect that **cannot** be expressed through naming or structure
2. A competent reader would be surprised or confused without the comment
3. The comment explains the **why** — not the what or how

### Format:
- One line max; no block comments in implementation code
- No period at the end
- No capitalization of the subject (it's a note, not a sentence opener)

```typescript
// good — explains a non-obvious constraint
await redis.set(key, value, 'EX', 299) // 1s under the license cache TTL to prevent races

// bad — restates what the code does
// set the redis key with an expiry
await redis.set(key, value, 'EX', 299)

// bad — references a ticket
// ABC-843: use 299s not 300s
await redis.set(key, value, 'EX', 299)
```

---

## Naming

- **Classes:** PascalCase
- **Variables, functions, methods:** camelCase
- **Files and directories:** kebab-case
- **Environment variables and constants:** UPPER_SNAKE_CASE
- **Go:** exported = PascalCase, unexported = camelCase, files = snake_case
- Functions start with verbs (`getUser`, `createOrg`, `validateToken`)
- Booleans use `is`, `has`, `can` (`isActive`, `hasPermission`, `canRetry`)
- No abbreviations except: `err`, `ctx`, `req`, `res`, `id`, `db`, `tx`, `i`, `j`
- Names must be self-documenting — if you feel the urge to comment a name, rename it instead

---

## Functions

- Single responsibility — one function does one thing
- Early returns over nested conditionals
- Max ~20 meaningful lines; extract if longer
- No side effects beyond the stated purpose
- Default parameters over null checks where possible
- Pass and return typed objects (RO-RO pattern) for functions with 3+ parameters

---

## TypeScript / NestJS

- No `any` — use explicit types, generics, or `unknown` with narrowing
- No type assertions (`as X`) unless narrowing after a guard
- DTOs validated with `class-validator`; never pass raw request body to services
- One export per file
- No blank lines inside function bodies
- Services own business logic; controllers are thin dispatchers
- Inject dependencies via constructor; never `new` a service or repository directly
- `PrismaService` is a singleton — inject it, don't instantiate
- Errors: throw typed NestJS exceptions (`NotFoundException`, `BadRequestException`) from services; let global filters handle HTTP mapping

```typescript
// good
async findOrganization(id: string): Promise<Organization> {
  const org = await this.prisma.organization.findUnique({ where: { id } })
  if (!org) throw new NotFoundException(`Organization ${id} not found`)
  return org
}

// bad — any type, raw error, business logic in controller
async getOrg(req: any) {
  try {
    return await db.query(`SELECT * FROM orgs WHERE id = '${req.id}'`)
  } catch (e) {
    return null
  }
}
```

---

## Go

- Errors are values — always check, never ignore (`_ =` is banned except in tests)
- Wrap errors with context: `fmt.Errorf("createOrg: %w", err)`
- No `panic` in library/service code; only acceptable in `main` for unrecoverable startup failures
- Exported types and functions get a one-line doc comment — no other comments unless the constraint rule above is met
- Table-driven tests with `t.Run`; subtests named in `snake_case`
- Use `context.Context` as first parameter on all IO-touching functions
- Config via struct populated from env; no `os.Getenv` scattered in business logic

```go
// good
func (r *orgRepository) Create(ctx context.Context, org Org) error {
    if _, err := r.client.PutItem(ctx, buildPutInput(org)); err != nil {
        return fmt.Errorf("orgRepository.Create: %w", err)
    }
    return nil
}

// bad — ignores error, no context, magic string
func createOrg(org Org) {
    r.client.PutItem(context.Background(), &dynamodb.PutItemInput{
        TableName: aws.String("license-organizations"),
    })
}
```

---

## Next.js / React

- Components are functions, never classes
- One component per file; filename matches the export name
- Props typed with an inline `interface` directly above the component
- No `useEffect` for derived state — compute it inline or use `useMemo`
- Fetch in Server Components where possible; Client Components only for interactivity
- Tailwind only — no inline `style={{}}`, no CSS modules (except Bryntum overrides)
- `useSocket()` is called exactly once in `WebSocketProvider`; consumers use `useWebSocket()`

---

## Error handling

- Handle errors at the boundary where you have enough context to act or log
- Never swallow errors silently (`catch {}` or `catch (e) {}` with no body)
- Never log and rethrow — pick one
- User-facing errors must be safe (no stack traces, no internal detail)

---

## Testing

- Co-locate unit tests with source (`foo.service.spec.ts` beside `foo.service.ts`, `foo_test.go` beside `foo.go`)
- Arrange-Act-Assert structure; one assertion focus per test
- Test names describe behaviour: `"returns 404 when org does not exist"` not `"test findOrg"`
- Stub at the boundary (mock the repository, not the database); never mock what you own
- One test file per source file; do not bundle unrelated tests together

---

## What to do before finishing

1. Run the project linter and fix all warnings — do not leave lint failures
2. Run affected unit tests — do not leave failing tests
3. Confirm no `any` types, no ticket refs in code or comments, no hardcoded secrets
4. Confirm every new function has a co-located test (or a clear reason it doesn't need one)
5. Confirm each new test actually fails without the change it covers — revert the fix, or force
   the condition it depends on (a slow response, a cold cache). A test that also passes against
   the broken code has proven nothing, however green it is
6. If the change alters anything an operator sees, capture a screenshot of the **settled**
   rendered state — waiting for the data it depends on to resolve, not a mid-load frame — and
   hand it back with the change. Before *and* after when fixing a visual regression, and say what
   it was taken against: a screenshot of stubbed data proves the component renders, not that the
   feature works
