# Example: a minimal project after `install.sh`

This is what your project's directory looks like a few minutes after running:

```bash
cd ~/code/my-app
curl -sSL https://raw.githubusercontent.com/evkorzhavin/memory/main/install.sh | bash
```

```
my-app/
├── .claude/
│   └── settings.json          ← hooks wired up
├── knowledge/
│   ├── index.md               ← edit this first
│   ├── concepts/              ← (empty — fills in over time)
│   ├── connections/           ← (empty)
│   └── log.md
├── daily/                     ← (empty — fills as you work)
└── …your existing project files…
```

## Day 1 — write `index.md` by hand

Replace the scaffold's `knowledge/index.md` with one that describes *your* project:

```markdown
# Wiki — my-app

> Auto-loaded into every Claude Code session.

## Project

my-app is a Next.js + Postgres SaaS. ~30k LOC. Stack: Next.js 14, Drizzle ORM,
Better Auth. Hosted on Fly.io. ~1200 users.

## Concepts

- [[architecture]] — Module layout, boundaries between web / worker / db
- [[deployment]] — Fly.io setup, blue-green rollout, rollback
- [[billing]] — Stripe integration, webhook flow
- [[testing]] — Vitest + Playwright, CI matrix

## Deep resources

- `README.md` — public-facing
- `CLAUDE.md` — agent rules
- `Doc/runbook-deploy.md` — full deployment runbook

## Last update

2026-04-29: initial scaffold.
```

Don't worry that the `[[architecture]]`, `[[deployment]]`, etc. files don't exist
yet. They'll get created by `compile.py` from your daily logs over the next week.
For the moment you just need the index to declare what the agent should expect.

## Day 7 — what you have after a week of work

```
my-app/
├── knowledge/
│   ├── index.md
│   ├── concepts/
│   │   ├── architecture.md       ← created by compile.py from a daily log
│   │   ├── billing.md
│   │   ├── deployment.md
│   │   ├── testing.md
│   │   └── auth-gotchas.md       ← surprise concept, extracted from a debugging session
│   ├── connections/
│   │   └── auth-billing-userid.md  ← cross-cutting issue compile.py noticed
│   └── log.md                    ← audit trail of compiles
├── daily/
│   ├── 2026-04-23.md             ← raw transcripts, post-flush
│   ├── 2026-04-24.md
│   └── …
└── reports/
    └── lint-2026-04-29.md        ← health check from `python3 ~/.claude/memory-scripts/lint.py`
```

You did almost nothing for this. You opened sessions, you worked, you closed them.
The system listened, and at the boundaries (and at 22:00 each night) it consolidated.

## Day 30 — what to actually do

By now you've noticed:
- A few articles in `concepts/` are slightly wrong because the LLM misread something.
  Open them, fix them, commit.
- Your `index.md` doesn't list a few useful articles that compile created. Add them.
- One article is a stub. Either flesh it out or delete it.

Run `python3 ~/.claude/memory-scripts/lint.py --structural-only` and triage the
issues. The system maintains shape; you maintain truth.

## Auto-memory (`~/.claude/projects/<id>/memory/`) — separate

The auto-memory layer is per-machine and not in this directory tree. As you work,
Claude Code's harness will accumulate `feedback_*.md` and `project_*.md` files there
based on your `/learn` invocations and the harness's own auto-write decisions.

You don't manage that directory directly the way you manage `knowledge/`. You write to
it via `/learn` or by hand, and the harness loads `MEMORY.md` automatically on every
session.
