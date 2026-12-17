---
name: ui-design
description: Design and build UI components and pages with brand compliance. Use when the user says "build a component", "design this page", "create a UI for X", or "make a new screen". Enforces the project's brand color guide, WCAG AA contrast, and consistent design patterns.
tools: Read, Edit, Write, Bash
---


> Host notes (Claude Code vs Codex tool names, artifact and scratchpad fallbacks): `<skills root>/_shared/hosts.md`.

# UI Design

Build new UI components and pages that are brand-compliant, accessible, and consistent with the existing design system.

## Phase 1: Find the project's brand guide

Before writing any styles, locate the brand constraints:

```bash
# Workspace / repo brand profile (resolve per <skills root>/_shared/profiles.md)
d=$(pwd); while [ "$d" != "/" ]; do [ -f "$d/.claude/profiles/brand.md" ] && echo "$d/.claude/profiles/brand.md"; d=$(dirname "$d"); done

# Legacy location
cat .claude/skills/brand/*.md 2>/dev/null

# Check CLAUDE.md for color/design notes
grep -i "color\|brand\|palette\|theme\|tailwind" CLAUDE.md 2>/dev/null

# Check for a Tailwind config with custom colors
cat tailwind.config.ts tailwind.config.js 2>/dev/null | grep -A 30 "colors"

# Check for a CSS variables / design token file
find . -name "*.css" -path "*/global*" -o -name "tokens.*" 2>/dev/null | head -5
```

If a brand guide exists, read it and follow it exactly. If not, use the project's existing color values — never introduce new ones without checking with the user.

## Phase 2: Understand the request

Gather:
- **What** — the component or page name and purpose
- **Where** — which route or parent layout it lives in
- **State** — what data it displays and what actions it exposes
- **Variants** — loading, empty, error states required?

Confirm understanding with the user before building if requirements are ambiguous.

## Phase 3: Design decisions (before writing code)

1. **Layout** — card, full-page, sidebar, modal, inline?
2. **Primary color** — which palette color leads this component?
3. **Typography hierarchy** — heading / body / label sizes
4. **Interactive states** — hover, active, disabled, focus-visible for every clickable element
5. **Responsive breakpoints** — mobile-first; does it stack or collapse on small screens?
6. **Accessibility** — ARIA roles, keyboard navigation, focus order

## Phase 4: Brand compliance checklist (apply during build)

### Colors
- [ ] Only colors from the project's defined palette used
- [ ] Primary CTA color is the designated interactive color
- [ ] Alert/error color used only for alerts — never decorative
- [ ] No off-brand or arbitrary hex values introduced

### Contrast (WCAG AA)
- [ ] Normal text on background ≥ 4.5:1 contrast ratio
- [ ] Large text and icons ≥ 3:1 contrast ratio
- [ ] Use https://webaim.org/resources/contrastchecker/ to verify any uncertain pair

### Component structure
- One component per file, exported as default
- Props typed with an explicit interface — no `any`
- Loading, empty, and error states handled — never silent blank space
- `'use client'` added only when interactivity requires it (Next.js App Router projects)

## Phase 5: Implement

Follow the project's existing file placement conventions:
- Reusable components → `components/<category>/<ComponentName>.tsx` (or equivalent)
- Pages → framework routing convention
- Page-specific sub-components → co-locate near the page

After building:
```bash
npm run lint && npx tsc --noEmit 2>/dev/null || npm run typecheck
```

Fix all errors before reporting done.

## Phase 6: Verify in browser

Use the Chrome MCP tools to:
1. Open the component's route
2. Screenshot the rendered output — wait for the data and gates it depends on to resolve first; a
   mid-load frame is not evidence of what was built
3. Confirm colors match the brand palette
4. Check mobile layout at 375px width
5. Verify no console errors

## Phase 7: Report

```
## UI Design Complete: <ComponentName>

### What was built
- <component/page> at <file path>
- Variants: <default / loading / empty / error>

### Brand compliance
- Colors: ✅ palette-only / ⚠️ <deviations noted>
- Contrast: ✅ WCAG AA / ⚠️ <issues>
- Responsive: ✅ / ⚠️

### Screenshots
<the settled rendered state, shown to the user here and attached to the PR — plus the 375px view>
Taken against: <live stack / fixtures>, and <anything stubbed to render it, or "nothing">

### How to use
<brief usage example or import path>
```
