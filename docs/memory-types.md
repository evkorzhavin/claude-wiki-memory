# Memory types

The `type:` field in every auto-memory file's frontmatter is mandatory. It forces a
triage decision and keeps the memory directory navigable as it grows.

There are exactly four types. If you can't pick one, the thing you're trying to save
probably doesn't belong in auto-memory.

---

## `feedback`

**Rules of engagement.** Things the user has corrected you on, or things they've
explicitly confirmed work for them.

### When to write

- The user said "no, don't do that" → save what you shouldn't do.
- The user said "yeah, that approach was right" → save what worked.
- You spent ten minutes debugging a recurring annoyance → save the fix-pattern.

### Body structure

```markdown
---
name: Short imperative title
description: One-sentence summary so future-Claude can decide if this is relevant
type: feedback
---

The rule itself, stated plainly.

**Why:** the reason — usually a past incident or strong preference.

**How to apply:** when this rule kicks in, and where the boundary is.
```

### Examples

```markdown
---
name: Integration tests against real DB
description: Mocks burned us once; never again on this codebase
type: feedback
---

Integration tests for billing must hit a real postgres in docker, not mocks.

**Why:** Q3 incident — mocks made tests pass while a migration broke prod.

**How to apply:** anything in `lib/billing/` or `db/migrations/` — use the
`testdb` fixture. Unit tests for pure-logic functions can still mock.
```

```markdown
---
name: Don't summarize at end of every reply
description: User reads the diff; trailing summaries are noise
type: feedback
---

After making code changes, don't end with "I just changed X to do Y."

**Why:** the user reviews diffs directly, repeated summaries waste their attention.

**How to apply:** in this project. End-of-turn summary should be one sentence
about what changed, max — the diff speaks for itself.
```

### When *not* to use feedback

- Codebase facts ("this project uses Drizzle ORM"). → wiki.
- Current sprint state ("we're freezing merges this week"). → `project`.
- Personal preferences with no reason ("the user prefers X"). → these decay; ask why.

---

## `project`

**What is true *right now*.** Decisions, deadlines, in-progress migrations,
stakeholder asks, recently-resolved incidents.

### When to write

- A decision was just made.
- A deadline was set.
- A migration is in progress and won't finish today.
- An incident happened and the work to fix it spans multiple sessions.

### Body structure

Same frontmatter; same `**Why:**` / `**How to apply:**` body.

```markdown
---
name: Feature freeze 2026-03-05
description: No non-critical merges after this date; mobile branch cuts
type: project
---

Merge freeze begins 2026-03-05 (mobile team is cutting a release branch on 2026-03-07).

**Why:** mobile release; bugs frozen into the cut would block their ship.

**How to apply:** flag any non-critical PR work the user proposes for after 2026-03-05.
After 2026-03-12 (mobile's tag), this memory expires — delete it then.
```

### Critical rule: absolute dates only

When the user says "next Thursday," translate to `2026-03-05` before saving. Relative
dates rot the moment the calendar moves on; the memory file outlives the conversation.

### When *not* to use project

- Architectural facts. → wiki.
- Repeating user preferences ("they always want X"). → `feedback`.
- Anything you'd write in a runbook for someone else to follow. → wiki / `Doc/`.

---

## `user`

**Who the human is.** Their role, their expertise, their goals, what they already
know, what they're not interested in.

### When to write

- The user reveals a fact about themselves that should colour future explanations.
- They mention experience level or domain background.
- They state a long-term goal that's bigger than any one task.

### Body structure

A factual paragraph. The `**Why:**` and `**How to apply:**` lines are optional here —
the body is essentially a description of the user.

```markdown
---
name: User profile
description: Senior backend engineer, new to frontend in this repo
type: user
---

Ten years of Go and Rust. New to React in general and to this project's frontend
specifically. Frame frontend explanations in terms of backend analogues
(state = mutex, effect = goroutine, etc.) when it helps. Strong preference for
"why does this work" over "do this incantation." Skips ahead in tutorials.
```

### When *not* to use user

- "User said this once" — wait for the pattern.
- Project-specific role ("they're the backend lead on Project X") — that's `project`.
- Their preferences about how the agent works → `feedback`.

---

## `reference`

**Pointers to external systems.** Where information lives that isn't in this codebase.

### When to write

- The user mentions an external dashboard / tracker / wiki and what it's for.
- You learn that "this kind of bug gets filed in <Linear project>."
- You learn that "the oncall page that gets paged is <URL>."

### Body structure

```markdown
---
name: Pipeline bug tracker
description: Linear project INGEST — where pipeline bugs land
type: reference
---

Pipeline / ingestion bugs are tracked in Linear project `INGEST`.

**Why:** prior conversation revealed the team uses Linear for bugs and Slack for
dev questions; INGEST specifically scopes to the data pipeline.

**How to apply:** when the user asks about a pipeline bug, suggest they look in
Linear's INGEST project before grepping the codebase.
```

### When *not* to use reference

- Internal docs in this repo (wiki / runbook). → wiki.
- Production secrets — these go in your secrets manager, not memory.
- One-off URLs that won't be useful next week.

---

## How they interact

A typical project's `memory/` ends up with roughly:

- 60% `feedback` — most rules of engagement, accumulated over months.
- 25% `project` — half a dozen current things.
- 5% `user` — usually one entry, sometimes two.
- 10% `reference` — pointers to the four or five external systems that matter.

If your distribution is wildly different, look at why. Lots of `project` entries that
never expire? Probably they should have been `feedback` or wiki articles. Lots of
`user` entries? You're storing facts there that belong in `feedback`.

---

## The frontmatter explained

Every memory file starts with:

```markdown
---
name: Title that reads on its own
description: One sentence — used to decide relevance in future sessions
type: feedback | project | user | reference
---
```

- **`name`** is the human-readable title. Shown in `/learn` confirmation messages and in
  the index line.
- **`description`** is the one-liner future Claude reads first. If you can't write a
  good one, the memory probably isn't crisp enough.
- **`type`** drives navigation and decay rules.

Then the body, with the `**Why:**` / `**How to apply:**` structure for `feedback` and
`project`. For `user` and `reference`, a factual paragraph is fine.

---

## The index line

After writing a memory file, add a line in `MEMORY.md`:

```markdown
- [Title](feedback_filename.md) — one-sentence hook, ≤ 150 characters
```

The whole `MEMORY.md` file is loaded into the LLM's system prompt on every session
start. Past line ~200 it gets truncated. Each line should let future-Claude decide in
about a second whether to open the file.

If a hook needs more than 150 characters to make sense, it's actually two memories.
Split them.
