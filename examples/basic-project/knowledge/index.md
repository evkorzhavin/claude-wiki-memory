# Wiki — my-app

> Автоматически загружается в каждую сессию Claude Code.

## Проект

my-app — Next.js + Postgres SaaS. ~30k LOC. Стек: Next.js 14, Drizzle ORM,
Better Auth. Хостинг — Fly.io. ~1200 пользователей.

## Концепты

- [[architecture]] — Layout модулей, границы web / worker / db
- [[deployment]] — Fly.io setup, blue-green rollout, rollback
- [[billing]] — Stripe интеграция, webhook flow
- [[testing]] — Vitest + Playwright, CI matrix
- [[auth-gotchas]] — Сюрпризы в session model Better Auth

## Связи

- [[auth-billing-userid]] — User ID в Better Auth vs наши внутренние user ID

## Глубокие ресурсы

- `README.md` — публичное описание проекта
- `CLAUDE.md` — правила агента
- `Doc/runbook-deploy.md` — полный runbook деплоя
- `Doc/runbook-incident.md` — что делать во время инцидентов
- `FIXES.md` — рецепты для известных повторяющихся проблем

## Последнее обновление

2026-04-29: извлёк `auth-gotchas` и `auth-billing-userid` из дебаггинга этой недели.
