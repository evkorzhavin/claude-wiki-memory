# claude-wiki-memory

> Двухслойная персистентная память для [Claude Code](https://claude.ai/code) — курируемая wiki в репозитории проекта плюс структурированная auto-memory в харнесе. Без векторной БД. Без фоновых сервисов. Без телеметрии.

```bash
curl -sSL https://raw.githubusercontent.com/evkorzhavin/claude-wiki-memory/main/install.sh | bash
```

Этого достаточно. Открой Claude Code в любом проекте — wiki подгружается на старте сессии, хуки сохраняют важные факты при её закрытии, slash-команды позволяют записать в память вручную в нужный момент.

Документация полностью на русском. Скрипты/код — комментарии на английском, промпты к LLM выбираются через `CWM_LANGUAGE=ru` или `en`.

---

## Содержание

1. [Зачем ещё одна система памяти?](#зачем-ещё-одна-система-памяти)
2. [Что она делает](#что-она-делает)
3. [Pipeline (как всё связано)](#pipeline)
4. [Установка](#установка)
5. [Использование](#использование)
6. [Конфигурация (env vars)](#конфигурация)
7. [Документация](#документация)
8. [Статус и лицензия](#статус)

---

## Зачем ещё одна система памяти?

Сравнение с [`claude-mem`](https://github.com/thedotmack/claude-mem) и [`agentmemory`](https://github.com/rohitg00/agentmemory) — этот проект намеренно ставит **меньше инфраструктуры и больше дисциплины**.

| | `claude-mem` | `agentmemory` | **claude-wiki-memory** |
|---|---|---|---|
| Хранение | SQLite + Chroma vector DB | iii-engine + in-memory vector index | Markdown файлы в твоём репо |
| Поиск | семантический (embeddings) | BM25 + vectors + KG | grep + контекстное окно LLM |
| Захват | авто, каждый PostToolUse | авто, 12 хуков | flush на SessionEnd / PreCompact + ручной |
| Фоновые сервисы | worker на `:37777` | сервисы на `:3111` и `:3113` | нет |
| Зависимости | Bun + Python `uv` + Chroma | iii-engine + embedding model | `python3` + (опционально) `claude-agent-sdk` |
| Гарантия загрузки | retrieval ≈ эвристика | retrieval ≈ эвристика | 100% — индекс инжектится дословно |
| Лучше всего для | «помни всё» | «помни всё, локально» | «помни нужное, осознанно» |

Если ты доверяешь LLM фильтровать за тебя — выбери одну из двух других. Если хочешь курируемую базу знаний, которая *также* захватывает разговор когда есть смысл — это для тебя.

Полное сравнение — [`docs/vs-claude-mem-and-agentmemory.md`](docs/vs-claude-mem-and-agentmemory.md).

---

## Что она делает

Два слоя работают параллельно:

```
┌────────────────────────────────────────────┬───────────────────────────────────────────┐
│         СЛОЙ 1 — WIKI                      │      СЛОЙ 2 — AUTO-MEMORY                 │
│         (живёт в твоём репо)               │      (живёт в ~/.claude/projects/<id>/)   │
├────────────────────────────────────────────┼───────────────────────────────────────────┤
│ knowledge/                                 │ memory/                                   │
│ ├── index.md           ← точка входа       │ ├── MEMORY.md         ← точка входа       │
│ ├── concepts/                              │ ├── feedback_*.md                         │
│ │   ├── architecture.md                    │ ├── project_*.md                          │
│ │   ├── billing.md                         │ ├── user_*.md                             │
│ │   └── …                                  │ └── reference_*.md                        │
│ ├── connections/                           │                                           │
│ ├── daily/             ← сырые транскрипты │                                           │
│ └── log.md                                 │                                           │
│                                            │                                           │
│ Грузит:    SessionStart hook → index.md    │ Грузит:    харнес Claude Code → MEMORY    │
│ Обновляет: SessionEnd / PreCompact +       │ Обновляет: /learn (и ты руками)           │
│            ручные правки                   │                                           │
│ Хранит:    архитектуру, паттерны, фиксы    │ Хранит:    предпочтения, правила, статус  │
│ В git:     да                              │ В git:     нет (per-machine)              │
└────────────────────────────────────────────┴───────────────────────────────────────────┘
```

Оба грузятся каждую сессию. Они не дублируют друг друга — у них разная аудитория (команда / агент) и разный жизненный цикл (проект / твоё взаимодействие с агентом). Полное описание архитектуры — [`ARCHITECTURE.md`](ARCHITECTURE.md).

---

## Pipeline

```
Сессия Claude Code
    │
    ├─ SessionStart hook ──► читает knowledge/index.md, инжектит как additionalContext
    │
    ├─ [ты работаешь]
    │
    └─ SessionEnd hook  ──► читает transcript.jsonl, пишет в /tmp/cwm_flush_*
                            запускает flush.py в фоне (detached)
                                │
                                ├─ вызывает Claude через claude-agent-sdk
                                ├─ извлекает ключевые факты (или "FLUSH_OK" → выкидывает)
                                ├─ дописывает в knowledge/daily/<дата>.md
                                └─ если после 22:00 — запускает compile.py
                                        │
                                        └─ переписывает knowledge/concepts/*.md из daily-логов
```

Плюс отдельно:

- **`/learn`** — захватить один сфокусированный урок из текущей сессии в нужное место.
- **`/remember <query>`** — поискать что-то по обоим слоям памяти.
- **`compile.py --all`** — пересобрать все daily-логи в wiki.
- **`query.py "Как работает X?"`** — задать вопрос wiki из терминала.
- **`lint.py`** — семь health-проверок (битые ссылки, сироты, устаревшие статьи, противоречия).

---

## Установка

### Вариант 1 — одной командой (рекомендуется)

```bash
cd /путь/к/твоему/проекту
curl -sSL https://raw.githubusercontent.com/evkorzhavin/claude-wiki-memory/main/install.sh | bash
```

Что произойдёт:
1. Установятся три хука в `~/.claude/hooks/cwm-*.py`
2. Установятся шесть скриптов в `~/.claude/memory-scripts/`
3. Установятся две slash-команды в `~/.claude/commands/`
4. В **текущей директории** появятся `knowledge/`, `daily/`, и (если ещё нет) `.claude/settings.json` с прописанными хуками
5. Если `.claude/settings.json` уже есть — хуки **примерджатся** в него, остальные настройки не пострадают

Установщик идемпотентен: повторный запуск обновит файлы хуков/скриптов на месте, но никогда не перезапишет твой контент.

### Вариант 2 — посмотреть скрипт перед запуском

```bash
curl -sSL https://raw.githubusercontent.com/evkorzhavin/claude-wiki-memory/main/install.sh | less
# если ок — запустить
curl -sSL https://raw.githubusercontent.com/evkorzhavin/claude-wiki-memory/main/install.sh | bash
```

### Вариант 3 — через клон репо

```bash
git clone https://github.com/evkorzhavin/claude-wiki-memory.git ~/src/claude-wiki-memory
cd /путь/к/твоему/проекту
~/src/claude-wiki-memory/install.sh
```

### Опционально: claude-agent-sdk

Хуки сами по себе работают на чистом stdlib Python. Скрипты (`flush.py`, `compile.py`, `query.py`, проверка противоречий в `lint.py`) общаются с Claude через:

```bash
pip install claude-agent-sdk
```

Без него:
- `flush.py` сохранит сырой фрагмент разговора в daily-лог (данные не теряются, просто без сжатия LLM)
- `compile.py`, `query.py` и LLM-проверка в lint выйдут с предупреждением

Wiki (Слой 1) и auto-memory (Слой 2) работают и без SDK — теряется только авто-суммаризация.

Подробности об установке — [`INSTALL.md`](INSTALL.md).

---

## Использование

### Ежедневная работа — ничего не делать

Открыл Claude Code в проекте — wiki подгрузилась автоматически. Поработал — закрыл сессию — flush в фоне извлёк ключевые факты в `daily/<дата>.md`. После 22:00 — compile перепишет статьи в `knowledge/concepts/`.

### Когда нужно вручную

| Команда | Когда использовать |
|---|---|
| `/learn` | После нетривиального бага, инцидента, неожиданного открытия — записать один урок |
| `/remember <тема>` | Найти, что мы уже знаем по теме |
| `python3 ~/.claude/memory-scripts/compile.py` | Принудительная компиляция daily-логов в wiki |
| `python3 ~/.claude/memory-scripts/compile.py --all` | Пересобрать все логи с нуля |
| `python3 ~/.claude/memory-scripts/query.py "вопрос"` | Спросить wiki из терминала |
| `python3 ~/.claude/memory-scripts/lint.py --structural-only` | Быстрая структурная проверка (без LLM) |
| `python3 ~/.claude/memory-scripts/lint.py` | Полная проверка с LLM (платная, найдёт противоречия) |

### Что писать руками

`knowledge/index.md` — главный файл. Замени scaffold на описание твоего проекта (≤8000 символов). Это файл, который агент видит на каждой сессии.

Пример минимального `index.md`:

```markdown
# Wiki — my-app

> Автоматически загружается в каждую сессию Claude Code.

## Проект

my-app — Next.js + Postgres SaaS. ~30k строк. Стек: Next.js 14, Drizzle ORM,
Better Auth. Хостинг — Fly.io. ~1200 пользователей.

## Концепты

- [[architecture]] — структура модулей, границы web / worker / db
- [[deployment]] — Fly.io, blue-green rollout, rollback
- [[billing]] — Stripe, webhook flow
- [[testing]] — Vitest + Playwright, CI matrix

## Глубокие ресурсы

- `README.md` — публичное описание
- `CLAUDE.md` — правила агента
- `Doc/runbook-deploy.md` — runbook деплоя

## Последнее обновление

2026-04-29: первичная установка.
```

Дальше — пиши. Через неделю-другую `compile.py` начнёт автоматически создавать статьи в `concepts/` из накопленных daily-логов.

### Auto-memory (Слой 2)

Файлы в `~/.claude/projects/<project-id>/memory/` ты пишешь либо через `/learn`, либо руками. Подробный гайд по типам (`user` / `feedback` / `project` / `reference`) и формату — [`docs/memory-types.md`](docs/memory-types.md). Что хорошо/плохо сохранять — [`docs/writing-good-memories.md`](docs/writing-good-memories.md).

---

## Конфигурация

Всё через переменные окружения. Дефолты разумные; ничего обязательного.

| Переменная | По умолчанию | Назначение |
|---|---|---|
| `CWM_PROJECT_ROOT` | `$cwd` | Корень проекта (от него считаются остальные пути) |
| `CWM_KNOWLEDGE_DIR` | `$root/knowledge` | Где лежит wiki |
| `CWM_DAILY_DIR` | `$root/daily` | Куда писать сырые daily-логи |
| `CWM_SCRIPTS_DIR` | `~/.claude/memory-scripts` | Где живёт движок |
| `CWM_MAX_INDEX_CHARS` | `8000` | Лимит символов для инжекта на старте сессии |
| `CWM_MAX_TURNS` | `30` | Сколько turns брать из транскрипта при flush |
| `CWM_MAX_TRANSCRIPT_CHARS` | `15000` | Лимит символов на flush |
| `CWM_FLUSH_DEDUP_SECONDS` | `60` | Окно дедупа: пропускаем повторные flush одной сессии |
| `CWM_COMPILE_AFTER_HOUR` | `22` | Час, после которого разрешён авто-compile |
| `CWM_MIN_TURNS_SESSION_END` | `1` | Минимум turns для запуска flush из SessionEnd |
| `CWM_MIN_TURNS_PRE_COMPACT` | `5` | Минимум turns для запуска flush из PreCompact |
| `CWM_MAX_FLUSH_TURNS` | `2` | Бюджет turns LLM на flush |
| `CWM_MAX_COMPILE_TURNS` | `30` | Бюджет turns LLM на compile |
| `CWM_MAX_QUERY_TURNS` | `15` | Бюджет turns LLM на query |
| `CWM_LANGUAGE` | `en` | Язык LLM-промптов; `ru` для русского |

Установить навсегда — `export CWM_LANGUAGE=ru` в `~/.bashrc` (или `~/.zshrc`).

---

## Документация

- [`ARCHITECTURE.md`](ARCHITECTURE.md) — как работают два слоя, за что отвечает каждый файл, почему сделано так
- [`INSTALL.md`](INSTALL.md) — все варианты установки, верификация, кастомные пути
- [`docs/how-it-works.md`](docs/how-it-works.md) — pipeline пошагово с диаграммами
- [`docs/memory-types.md`](docs/memory-types.md) — `feedback` / `project` / `user` / `reference`, шпаргалка
- [`docs/writing-good-memories.md`](docs/writing-good-memories.md) — что сохранять, что пропускать
- [`docs/troubleshooting.md`](docs/troubleshooting.md) — типичные проблемы и решения
- [`docs/vs-claude-mem-and-agentmemory.md`](docs/vs-claude-mem-and-agentmemory.md) — честное сравнение с двумя конкурентами

---

## Статус

Это очищенная и обобщённая версия системы памяти, которая несколько месяцев работает на боевом русскоязычном SaaS. Паттерны, заложенные в неё, оплачены реальными багами.

Это намеренно не фреймворк. Это маленькая горка Python и три хука Claude Code — всё читается за один присест. Дисциплину приноси свою; инструмент не лезет в твою работу.

## Лицензия

MIT. См. [`LICENSE`](LICENSE).
