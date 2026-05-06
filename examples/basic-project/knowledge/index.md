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
- [[auth-gotchas]] — Surprises in Better Auth's session model

## Connections

- [[auth-billing-userid]] — Better Auth user IDs vs. our internal user IDs

## Deep resources

- `README.md` — public-facing project description
- `CLAUDE.md` — agent rules
- `Doc/runbook-deploy.md` — full deployment runbook
- `Doc/runbook-incident.md` — what to do during outages
- `FIXES.md` — recipes for known recurring problems

## Last update

2026-04-29: extracted `auth-gotchas` and `auth-billing-userid` from this week's debugging.
