# Установка

Однострочник лежит в [`README.md`](README.md). Этот файл — для всего остального: проверка установщика перед запуском, ручная установка, кастомные пути, обновление, удаление.

---

## Рекомендуемый способ — curl | bash

```bash
cd /путь/к/твоему/проекту
curl -sSL https://raw.githubusercontent.com/evkorzhavin/claude-wiki-memory/main/install.sh | bash
```

Запускай из директории проекта, который хочешь обустроить. Установщик:

1. Скачает три хука в `~/.claude/hooks/cwm-*.py`.
2. Скачает шесть скриптов в `~/.claude/memory-scripts/`.
3. Скачает две slash-команды в `~/.claude/commands/`.
4. В **текущей директории** создаст `knowledge/`, `daily/`, и (если файла нет) `.claude/settings.json` с прописанными хуками.
5. Если `.claude/settings.json` уже есть — вставит хуки в него, не трогая остального.

Контентные файлы не перезаписывает. Пропущенные пути печатает как `! exists, skipping`.

Аудит перед запуском:

```bash
curl -sSL https://raw.githubusercontent.com/evkorzhavin/claude-wiki-memory/main/install.sh | less
```

---

## Ручная установка (без `curl | bash`)

Если хочешь видеть, что происходит:

```bash
git clone https://github.com/evkorzhavin/claude-wiki-memory.git ~/src/claude-wiki-memory
cd /путь/к/твоему/проекту
~/src/claude-wiki-memory/install.sh
```

Установщик детектит, что запущен из локального клона, и копирует файлы вместо скачивания.

Совсем руками:

```bash
# 1. хуки
mkdir -p ~/.claude/hooks
cp ~/src/claude-wiki-memory/hooks/session-start.py ~/.claude/hooks/cwm-session-start.py
cp ~/src/claude-wiki-memory/hooks/session-end.py   ~/.claude/hooks/cwm-session-end.py
cp ~/src/claude-wiki-memory/hooks/pre-compact.py   ~/.claude/hooks/cwm-pre-compact.py
chmod +x ~/.claude/hooks/cwm-*.py

# 2. скрипты
mkdir -p ~/.claude/memory-scripts
cp ~/src/claude-wiki-memory/scripts/*.py ~/.claude/memory-scripts/
chmod +x ~/.claude/memory-scripts/{flush,compile,query,lint}.py

# 3. slash-команды
mkdir -p ~/.claude/commands
cp ~/src/claude-wiki-memory/commands/*.md ~/.claude/commands/

# 4. scaffold проекта
cd /путь/к/твоему/проекту
mkdir -p knowledge/concepts knowledge/connections daily
cp ~/src/claude-wiki-memory/templates/knowledge/index.md knowledge/index.md
cp ~/src/claude-wiki-memory/templates/knowledge/log.md   knowledge/log.md

# 5. settings.json — см. templates/.claude/settings.json как референс
```

---

## Опционально: claude-agent-sdk

Хукам не нужны Python-пакеты. *Скриптам* (`flush.py`, `compile.py`, `query.py`, проверке противоречий в `lint.py`) нужно общаться с Claude через:

```bash
pip install claude-agent-sdk
```

Без него:
- `flush.py` сохраняет сырой фрагмент разговора в daily-лог.
- `compile.py`, `query.py`, и LLM lint check выходят с пометкой.

Сама wiki (Слой 1, навигация) и auto-memory (Слой 2) работают без SDK. Теряется только шаг авто-суммаризации.

---

## Обновление

Перезапусти установщик. Файлы хуков и скриптов перезапишутся. Шаблоны — нет: твой `knowledge/index.md`, твой `MEMORY.md`, твои daily-логи — всё сохранится.

```bash
curl -sSL https://raw.githubusercontent.com/evkorzhavin/claude-wiki-memory/main/install.sh | bash
```

---

## Удаление

```bash
curl -sSL https://raw.githubusercontent.com/evkorzhavin/claude-wiki-memory/main/uninstall.sh | bash
```

Удалит хуки, скрипты, slash-команды и записи `cwm-*` из `.claude/settings.json` твоего проекта. `knowledge/`, `daily/`, `reports/` оставит — это контент, не инфраструктура. Чтобы удалить и контент тоже, uninstaller печатает точную команду `rm -rf` для копипаста.

---

## Кастомные пути

Установщик предполагает стандартный layout Claude Code. Если у тебя по-другому:

```bash
# пример: установить скрипты в XDG_DATA_HOME вместо ~/.claude/memory-scripts
CWM_SCRIPTS_DIR="$XDG_DATA_HOME/claude-wiki-memory" \
  ./install.sh
```

Хуки понимают все `CWM_*` env vars из [`README.md`](README.md). Если меняешь `CWM_SCRIPTS_DIR`, хукам тоже надо об этом знать — проще всего сделать shell-обёртку в `~/.claude/hooks/`, которая экспортирует переменную перед вызовом реального хука.

---

## Верификация установки

После установки, из директории проекта:

```bash
# 1. хуки на месте
ls ~/.claude/hooks/cwm-*

# 2. скрипты на месте
ls ~/.claude/memory-scripts/

# 3. scaffold проекта на месте
ls knowledge/

# 4. settings.json правильный
python3 -c "import json; print(json.load(open('.claude/settings.json'))['hooks'].keys())"
```

Должно вывести `dict_keys(['SessionStart', 'SessionEnd', 'PreCompact'])`.

Затем открой Claude Code в проекте. Первая сессия должна показать `Loading wiki memory...` в статус-баре. Инжектируемый контекст идёт в systemPrompt — его не видно, но он там.

### Тест хука вручную

```bash
# проверить, что session-start hook возвращает корректный JSON:
echo '{"cwd":"'$(pwd)'"}' | python3 ~/.claude/hooks/cwm-session-start.py
```

Должен вернуться JSON вида `{"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": "..."}}`. Если вывод пустой — `knowledge/index.md` отсутствует или пуст.

### Тест flush вручную

```bash
echo '**user**: hello
**assistant**: hi' > /tmp/test-flush.md
python3 ~/.claude/memory-scripts/flush.py /tmp/test-flush.md test-session-1
ls daily/
```

Если `claude-agent-sdk` установлен — в `daily/<сегодня>.md` появится запись (или сессия будет признана незначительной — тогда ничего). Если SDK нет — записи не будет, но и ошибок тоже.
