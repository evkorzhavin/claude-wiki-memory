# Пример: минимальный проект после `install.sh`

Так выглядит директория твоего проекта через несколько минут после запуска:

```bash
cd ~/code/my-app
curl -sSL https://raw.githubusercontent.com/evkorzhavin/claude-wiki-memory/main/install.sh | bash
```

```
my-app/
├── .claude/
│   └── settings.json          ← хуки прописаны
├── knowledge/
│   ├── index.md               ← редактируй это первым делом
│   ├── concepts/              ← (пусто — наполнится со временем)
│   ├── connections/           ← (пусто)
│   └── log.md
├── daily/                     ← (пусто — наполнится по мере работы)
└── …твои существующие файлы проекта…
```

## День 1 — пиши `index.md` руками

Замени scaffold-овский `knowledge/index.md` на тот, что описывает *твой* проект:

```markdown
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

## Глубокие ресурсы

- `README.md` — публичное описание
- `CLAUDE.md` — правила агента
- `Doc/runbook-deploy.md` — полный runbook деплоя

## Последнее обновление

2026-04-29: первичный scaffold.
```

Не переживай, что файлы `[[architecture]]`, `[[deployment]]` и т.д. ещё не существуют.
Они появятся через `compile.py` из твоих daily-логов в течение следующей недели.
Пока что нужен только индекс, декларирующий, что должен ожидать агент.

## День 7 — что у тебя есть после недели работы

```
my-app/
├── knowledge/
│   ├── index.md
│   ├── concepts/
│   │   ├── architecture.md       ← создан compile.py из daily-лога
│   │   ├── billing.md
│   │   ├── deployment.md
│   │   ├── testing.md
│   │   └── auth-gotchas.md       ← неожиданная концепция, извлечена из debugging-сессии
│   ├── connections/
│   │   └── auth-billing-userid.md  ← cross-cutting проблема, замеченная compile.py
│   └── log.md                    ← аудит-трейл компиляций
├── daily/
│   ├── 2026-04-23.md             ← сырые транскрипты после flush
│   ├── 2026-04-24.md
│   └── …
└── reports/
    └── lint-2026-04-29.md        ← health check от `python3 ~/.claude/memory-scripts/lint.py`
```

Ты для этого почти ничего не делал. Открывал сессии, работал, закрывал. Система слушала,
и на границах (плюс в 22:00 каждую ночь) консолидировала.

## День 30 — что реально стоит делать

К этому моменту ты заметишь:
- Несколько статей в `concepts/` слегка неправильные, потому что LLM что-то прочитал криво.
  Открой их, поправь, закоммить.
- Твой `index.md` не упоминает несколько полезных статей, которые создал compile. Добавь их.
- Одна статья — стаб. Либо раскрой, либо удали.

Запусти `python3 ~/.claude/memory-scripts/lint.py --structural-only` и разбери проблемы.
Система держит форму; ты держишь правду.

## Auto-memory (`~/.claude/projects/<id>/memory/`) — отдельно

Слой auto-memory — per-machine и не в этом дереве. По мере работы харнес Claude Code
будет накапливать там `feedback_*.md` и `project_*.md` файлы — на основе твоих вызовов
`/learn` и собственных решений харнеса.

Этой директорией ты не управляешь так же, как управляешь `knowledge/`. Пишешь в неё через
`/learn` или руками, и харнес автоматически грузит `MEMORY.md` каждую сессию.
