# Architecture

This file explains the *why* of every piece. If you only want to install and use the
system, read [`README.md`](README.md). If you want to understand its model of memory
well enough to extend it (or argue with its choices), read this.

---

## Mental model

There is no single "memory of a project." There are two questions an agent must answer
on every new session:

1. **"What is this project?"** — a stable, slow-changing artefact. Architecture, stack,
   conventions, paid-for lessons. Should be in the repo so the team owns it. Should load
   in full so nothing depends on the LLM "guessing" what's relevant.

2. **"What does this human want from me, right now?"** — a fast-changing, per-pair
   artefact. Their preferences, the current sprint's deadlines, the corrections they
   have given me in the last week. Belongs to the agent's harness, not the repo.

These have different read patterns, different update patterns, different lifetimes,
different audiences. Conflating them is the root cause of every memory product I've
looked at producing too much noise and being hard to trust.

So: **two layers, separate storage, separate update paths**.

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                            Claude Code session                              │
│                                                                             │
│  Loaded into system prompt:                                                 │
│    • CLAUDE.md (yours)                                                      │
│    • knowledge/index.md       ← Layer 1, via SessionStart hook              │
│    • ~/.claude/.../MEMORY.md  ← Layer 2, via the harness itself             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Layer 1 — Wiki (in your repo)

```
<project>/
├── knowledge/
│   ├── index.md              ← navigation only, ≤ 8000 chars
│   ├── concepts/             ← one article per concept
│   │   ├── architecture.md
│   │   ├── billing.md
│   │   └── …
│   ├── connections/          ← articles about how concepts interact
│   ├── qa/                   ← (optional) saved Q&A from query.py --file-back
│   └── log.md                ← compile audit trail
├── daily/                    ← raw conversation captures from flush.py
└── reports/                  ← lint output
```

### Why Markdown, not a database

Three reasons.

1. **It's already what humans write.** The team can read it without a tool. PRs can
   review changes the same way they review code. `git blame` works.
2. **It survives every editor outage.** No worker process, no port to keep alive.
3. **It composes with the rest of your knowledge.** `FIXES.md`, `CLAUDE.md`,
   `Doc/runbook-X.md` — all the same kind of object. The agent can grep or Read across
   them with no special API.

A vector DB would offer fuzzy retrieval, but the agent already has retrieval — it's the
LLM. What it doesn't have is *guarantees* about what will be in its context window.
Markdown + `index.md` provides that guarantee.

### Why the index is special

`knowledge/index.md` is not a memory entry. It's a **navigation file** that gets
verbatim-injected into every session via the `SessionStart` hook. It tells the agent:
"these are the names of all the concepts I know, here's a one-liner for each, and here
are the deep-resource files you can `Read` directly when needed."

The 8000-char limit is what makes this tractable. You can't shove 25 architectural
articles into every session. But you *can* shove 25 one-line links into every session,
and the agent knows where to look when a question lands.

### How daily logs become wiki articles

```
session ─► flush.py ─► daily/2026-04-29.md ─► compile.py ─► concepts/*.md
```

`flush.py` is the trigger. It runs in the background after `SessionEnd` (or
`PreCompact`), reads the last ~30 turns, asks the LLM "is anything here worth
remembering?" If yes, it appends a structured block to today's daily log. If no,
returns `FLUSH_OK` and the file isn't touched. This is the *first* filter — it kills
the "everything is captured, the database fills with noise" failure mode that auto-capture
systems suffer from.

`compile.py` is the second filter. It reads accumulated daily logs and rewrites the
articles in `concepts/`. It's slower, more expensive, and runs on a schedule (default:
after 22:00) or on demand. The point of separating it from `flush` is that compilation
is a *judgment* operation — what concepts deserve their own page, which existing pages
need updates, what links to draw — and judgment shouldn't run in a hot path.

Both call the LLM. `flush.py` uses 2 turns; `compile.py` uses up to 30. If the
`claude-agent-sdk` isn't installed, `flush.py` falls back to saving the raw fragment
to the daily log so you don't lose anything; `compile.py` skips with a message.

### Why a 22:00 compile threshold

Compilation rewrites articles. If it ran during your work session, you'd see your wiki
shift under you and have to deal with merge conflicts at the worst time. Running it
after-hours (configurable) means the wiki is stable when you're working and gets
updated when you're not.

### Lint as the project's `tsc --noEmit`

The wiki rots without enforcement. `lint.py` runs seven checks:

| # | Check | Why it exists |
|---|---|---|
| 1 | Broken `[[wikilinks]]` | Articles renamed without updating references |
| 2 | Orphan pages | Articles that nothing links to are usually obsolete |
| 3 | Uncompiled daily logs | Failures in the compile pipeline you forgot about |
| 4 | Stale articles | Daily log changed after compile — recompile needed |
| 5 | Missing back-links | If A links to B, B should mention A — graph-density check |
| 6 | Sparse articles (<200 words) | Stubs that never got fleshed out |
| 7 | Contradictions (LLM) | Two articles say incompatible things |

Checks 1-6 are pure structure — free, fast, run them in CI. Check 7 calls the LLM and
costs money; run it weekly, not on every commit.

---

## Layer 2 — Auto-memory (in `~/.claude/`)

```
~/.claude/projects/<project-id>/memory/
├── MEMORY.md              ← index, ≤ 200 lines
├── feedback_*.md          ← work-style rules
├── project_*.md           ← current state, deadlines, decisions
├── user_*.md              ← who the user is
└── reference_*.md         ← pointers to external systems
```

### Why this is separate from the wiki

This memory is **per-machine, per-user, not in git**. It's where Claude Code itself
stores conversational artefacts — preferences the user has confirmed, corrections
they've issued, project facts that change weekly. Putting these in the repo would:

- Pollute the team's view with one developer's preferences.
- Couple your conversation history with your codebase's release lifecycle.
- Leak per-user state into PRs.

### Why four types

The frontmatter `type:` field is mandatory and forces a triage decision:

| Type | Lifetime | Whose perspective |
|---|---|---|
| `feedback` | months — until the underlying preference changes | how the agent should behave |
| `project` | days to weeks — until the deadline / decision passes | what is true now |
| `user` | years | who you are |
| `reference` | months | where data lives outside this repo |

If you can't pick a type, you're trying to write something that doesn't belong in
auto-memory. It probably belongs in the wiki (Layer 1) or in a runbook.

### Why every entry has `**Why:**` and `**How to apply:**`

A bare rule like "always use `--legacy-peer-deps`" is brittle: a future Claude reading
it can't tell when it stops applying. Add `**Why:** react-latex-next conflicts with
React 19 in this repo` and `**How to apply:** for `npm install` in this project only,
not its sub-tools` — now the same future Claude can judge edge cases.

This is the single highest-leverage convention in the whole system. Skip it and your
memory devolves into incantations.

---

## Hook lifecycle

Three Claude Code hooks. All Python, all idempotent, all bail fast on missing inputs.

```
┌── SessionStart ──┐  reads knowledge/index.md, returns it as additionalContext.
│                  │  Pure I/O, <1 second. No API call. Bails silently if no index.
└──────────────────┘

┌── SessionEnd ────┐  reads the transcript JSONL, takes last N turns, writes a
│                  │  tempfile, spawns flush.py in a *detached* process group
│                  │  (so closing Claude Code doesn't kill it).
└──────────────────┘

┌── PreCompact ────┐  same as SessionEnd but with a higher turn threshold so we
│                  │  don't flush noise on tiny conversations that get compacted.
└──────────────────┘
```

### Recursion guard

`flush.py` and `compile.py` both call the LLM through `claude-agent-sdk`, which is
itself implemented on top of Claude Code. Without protection, the SDK call would
trigger SessionEnd hooks, which would spawn another flush, ad infinitum.

Solution: every script that calls the SDK sets `CWM_INVOKED_BY` (and the legacy
`CLAUDE_INVOKED_BY`) before importing the SDK. Every hook checks for this variable
and exits 0 if present. Cheap, reliable, no race conditions.

### Why detached subprocess

If `flush.py` ran synchronously inside the SessionEnd hook, closing Claude Code would
kill the LLM call and the conversation's facts would be lost. `subprocess.Popen` with
`start_new_session=True` makes the flush its own process group; it survives the parent's
death. The cost is that you can't easily report flush errors back to the user — they
end up in `compile-errors.log`.

---

## State management

Two small JSON files in `~/.claude/memory-scripts/.state/`:

- `state.json` — `{ "compiled_hashes": {<date>: <sha256>}, "last_compile": <iso>, "total_compiles": N }`.
  Used by `compile.py` to skip already-processed logs and by `lint.py` to detect staleness.
- `last-flush.json` — `{ <session_id>: <unix_ts> }`. Used by `flush.py` to dedup back-to-back
  flushes from the same session (60-second window by default).

Both are written with full-file rewrites, no fsync. If they get corrupted you lose
*nothing real* — at worst, a redundant compile run. Hence no SQLite, no atomic file
swaps.

---

## What this system explicitly does not do

These are non-features by design, not omissions:

- **No vector search.** `query.py` ships the entire wiki to the LLM. If your wiki is
  too big for that, your `index.md` is wrong — split into more concepts and the index
  will guide retrieval naturally.
- **No automatic capture of every tool call.** Auto-capture systems amass noise and
  leak secrets (env vars, `docker exec` output, API responses). This system captures
  *summaries* via the LLM, only at session boundaries, and the LLM is instructed to
  return `FLUSH_OK` for boring sessions.
- **No telemetry.** Nothing phones home.
- **No background daemon.** Hooks fire on Claude Code events; scripts run on demand or
  spawned-and-detached. Nothing is listening on a port. There is nothing to keep alive.
- **No graph database.** The graph is encoded as `[[wikilinks]]` in plain Markdown.
  `lint.py` walks it for the structural checks.
- **No ranking model.** The LLM ranks by reading the wiki in order. The order is what
  you put in `index.md`. If retrieval feels off, fix the index.

If you want any of these, use [`claude-mem`](https://github.com/thedotmack/claude-mem)
or [`agentmemory`](https://github.com/rohitg00/agentmemory) — they're good at being
those things. This system is good at *not* being them.

---

## Failure modes you should know about

1. **`claude-agent-sdk` not installed.** Flush falls back to saving the raw transcript
   to the daily log — you keep the data. Compile / query / lint contradiction-check
   skip with a message.
2. **Daily log grows past LLM context window.** Compile will silently truncate. Run
   `compile.py --file daily/<date>.md` manually with a smaller log if needed.
3. **`index.md` exceeds 8000 chars.** Hook truncates with `... (truncated)`. The
   answer is to move detail into `concepts/` and keep the index lean.
4. **Two sessions flush within 60 seconds.** Second flush is dropped. Configurable via
   `CWM_FLUSH_DEDUP_SECONDS`.
5. **Compile launched twice in parallel.** A `flock`-based lock at
   `~/.claude/memory-scripts/.state/.compile.lock` ensures only one runs.
6. **You renamed an article.** Lint check 1 catches the broken `[[wikilink]]`. Either
   add a redirect article or update the references.
7. **Agent writes outside `knowledge/` during compile.** Compile snapshots the file
   tree before/after and logs an entry to `knowledge/compile-errors.log`. (The agent
   is run with `permission_mode=acceptEdits` and `cwd=knowledge/`, so this should
   never happen — but the check is there as defence in depth.)
