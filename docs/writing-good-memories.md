# Writing good memories

A memory you'll be glad you wrote in six months has three properties:

1. **Specific.** Names the file / function / flag / decision, not "be careful with the
   billing code."
2. **Justified.** Has a `**Why:**` line so future-you can judge edge cases.
3. **Bounded.** Has a `**How to apply:**` line so future-you knows where the rule stops.

Most of the rest of this document is corollaries.

---

## What to save

### ✅ Save: things paid for in real time

- A bug that took half a day to find. Save the *cause*, not the fix — the fix is in the
  diff. The cause is what the next person needs.
- A decision that surprised the team or required a meeting to make. Save what was
  considered and rejected, not just the chosen option.
- A correction the user issued more than once. The second time is the signal.

### ✅ Save: surprising correctness

- An unconventional approach the user explicitly endorsed.
- "This looks wrong but it's actually right because [hidden constraint]."
- A test that catches a bug class you wouldn't have thought to test for.

### ✅ Save: external context

- "We use Linear for bugs because Jira is the parent company's system and we don't
  have access."
- "The CI is set up this way because of [legacy thing]; don't 'fix' it."

### ❌ Skip: things that are already on disk

- File paths, function names, schema layouts → `grep`.
- Recent commits → `git log`.
- Code patterns → reading the code is faster than reading a memo about the code.
- Anything in `CLAUDE.md` already.

### ❌ Skip: ephemeral state

- Current conversation context.
- "What we're about to do." That's a TODO list, not memory.
- A bug you're mid-fix on. Wait until it's fixed and you understand it.

### ❌ Skip: vague instructions

- "Be careful." → with what, exactly?
- "Use best practices." → which ones, and where do they conflict?
- "Don't break things." → that's not a memory, that's a sigh.

---

## The `**Why:**` line is the most important line

Compare:

> Always use `--legacy-peer-deps` for npm install.

That's an incantation. The next time `npm install` fails for a *different* reason,
the agent applies this rule blindly and it doesn't help.

Now:

> Always use `--legacy-peer-deps` for npm install.
>
> **Why:** `react-latex-next` declares an incompatible React peer-dep. Without the flag,
> install fails on every CI run.
>
> **How to apply:** for `npm install` in this project's root only. If the project ever
> drops `react-latex-next`, delete this memory.

Now the future agent has:
- A specific failure mode to recognize.
- A scope (this project's root, not its sub-tools).
- An expiry condition (the dependency goes away).

The same body length, ten times the leverage.

---

## The `**How to apply:**` line is the second most important

Memories without scope drift into being unconditional rules. The `**How to apply:**`
line is where you write the boundary explicitly.

Common shapes:

- **Codebase scope.** "When editing `lib/billing/*`." / "Only for the mobile codebase."
- **Action scope.** "Before running migrations on prod." / "When deploying to staging."
- **State scope.** "Until we ship the new auth flow." / "Until 2026-03-12, then delete."
- **User scope.** "When the user is debugging." / "When the user explicitly asks for production."

Without scope, you'll find rules contradicting each other a year in.

---

## Don't save the obvious

A bad memory:

> The codebase uses Drizzle ORM.

That's in `package.json`. Save the things `package.json` doesn't say:

> When generating Drizzle migrations, always run `npm run db:generate -- --custom`
> for schema changes touching the `users` table.
>
> **Why:** the `users` table has a column whose type Drizzle's introspection gets
> wrong (text vs. uuid); custom mode lets us write the SQL by hand.
>
> **How to apply:** any migration touching `users.id` or `users.email`.

The first version is trivia. The second is hard-won knowledge.

---

## One memory per file

If a memory needs more than one `**Why:**` or covers multiple scopes, split it.

Symptom: your `description:` line ends up with "and." That's two memories.

Bad:
```markdown
---
name: Deploy and migration rules
description: Use safe-deploy.sh for deploys and run migrations against staging first
type: feedback
---
```

Better — two files:

```markdown
---
name: Deploy via safe-deploy.sh
description: Production deploys use safe-deploy.sh, never direct docker compose
type: feedback
---
```

```markdown
---
name: Migrations land in staging first
description: All schema migrations run on staging for 24h before prod
type: feedback
---
```

The cost is two files instead of one. The benefit is each rule has its own scope and
its own decay condition.

---

## Wiki vs memory: which to use

| If… | …it goes here |
|---|---|
| It's true for the team, not just you | `knowledge/` (wiki) |
| It's a code pattern or architectural fact | `knowledge/concepts/` |
| It's a war story / lesson from an incident | `references/learned-patterns.md` (in repo) |
| It's a fix recipe for a specific symptom | `FIXES.md` |
| It's about *how to work with you* specifically | `memory/feedback_*.md` |
| It's about who you are | `memory/user_*.md` |
| It's the current state of the project right now | `memory/project_*.md` |
| It's an external resource pointer | `memory/reference_*.md` |

When in doubt, prefer the wiki. Memories that should have been wiki articles get
duplicated across team members and rot independently. Wiki articles that should have
been memories pollute PRs with personal-preference noise.

---

## Maintenance

Memory rots. Schedule (or just do it):

- **Weekly:** open `MEMORY.md`, read every line. Anything that doesn't apply anymore →
  delete the file, delete the line.
- **Per project milestone:** review `project_*.md` files. Most should expire when the
  milestone ships.
- **Yearly:** look at `feedback_*.md` files. The ones that are *still* relevant are the
  load-bearing ones — make sure their `**Why:**` lines are still accurate.

The cost of stale memories is invisible: future-Claude applies a rule that no longer
holds, you don't notice because the rule still kind-of-works, and your reasoning gets
quietly worse over months. Pruning is the only defence.

A good rule of thumb: if `MEMORY.md` ever has a line you don't immediately recognize,
either re-read the file (and decide it's still useful) or delete both the line and
the file.
