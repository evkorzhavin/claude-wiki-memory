# Установка

Однострочник лежит в [`README.md`](README.md). Здесь — всё остальное: проверка установщика перед запуском, ручная установка, кастомные пути, обновление, удаление, верификация.

---

## Рекомендуемый способ — `curl | bash`

```bash
cd /путь/к/проекту
curl -sSL https://raw.githubusercontent.com/evkorzhavin/claude-wiki-memory/main/install.sh | bash
```

Запускай из директории проекта, который хочешь обустроить.

Что делает установщик:

1. Скачивает три хука в `~/.claude/hooks/cwm-*.py`
2. Скачивает шесть скриптов в `~/.claude/memory-scripts/`
3. Скачивает четыре слэш-команды в `~/.claude/commands/` — `learn`, `remember`, `compile`, `flush-status`
4. В **текущей** директории создаёт `knowledge/`, `daily/`, и (если нет файла) `.claude/settings.json` с прописанными хуками
5. Если `.claude/settings.json` уже есть — хуки **примерджатся** в него, остальные настройки не пострадают

Контентные файлы установщик не перезаписывает. Пропущенные пути печатает как `! exists, skipping`.

Если хочешь сначала почитать, что качаешь:

```bash
curl -sSL https://raw.githubusercontent.com/evkorzhavin/claude-wiki-memory/main/install.sh | less
```

---

## Ручная установка (без `curl | bash`)

Если хочешь видеть всё руками:

```bash
git clone https://github.com/evkorzhavin/claude-wiki-memory.git ~/src/claude-wiki-memory
cd /путь/к/проекту
~/src/claude-wiki-memory/install.sh
```

Установщик детектит, что запущен из локального клона, и копирует файлы вместо скачивания.

Совсем по шагам:

```bash
# 1. Хуки
mkdir -p ~/.claude/hooks
cp ~/src/claude-wiki-memory/hooks/session-start.py ~/.claude/hooks/cwm-session-start.py
cp ~/src/claude-wiki-memory/hooks/session-end.py   ~/.claude/hooks/cwm-session-end.py
cp ~/src/claude-wiki-memory/hooks/pre-compact.py   ~/.claude/hooks/cwm-pre-compact.py
chmod +x ~/.claude/hooks/cwm-*.py

# 2. Скрипты движка
mkdir -p ~/.claude/memory-scripts
cp ~/src/claude-wiki-memory/scripts/*.py ~/.claude/memory-scripts/
chmod +x ~/.claude/memory-scripts/{flush,compile,query,lint}.py

# 3. Слэш-команды
mkdir -p ~/.claude/commands
cp ~/src/claude-wiki-memory/commands/*.md ~/.claude/commands/

# 4. Scaffold проекта
cd /путь/к/проекту
mkdir -p knowledge/concepts knowledge/connections daily
cp ~/src/claude-wiki-memory/templates/knowledge/index.md knowledge/index.md
cp ~/src/claude-wiki-memory/templates/knowledge/log.md   knowledge/log.md

# 5. settings.json — см. templates/.claude/settings.json как референс
```

---

## Опционально: claude-agent-sdk

Хукам Python-пакеты не нужны. Скриптам (`flush.py`, `compile.py`, `query.py`, проверка противоречий в `lint.py`) — нужно общаться с Claude:

```bash
pip install claude-agent-sdk
```

Без него:
- `flush.py` сохраняет сырой фрагмент в daily-лог.
- `compile.py`, `query.py`, проверка противоречий выходят с пометкой.

Сама wiki (Слой 1, навигация) и auto-memory (Слой 2) работают без SDK — теряется только LLM-суммаризация.

---

## Обновление

Перезапусти установщик. Хуки и скрипты обновятся, твой контент не пострадает.

```bash
curl -sSL https://raw.githubusercontent.com/evkorzhavin/claude-wiki-memory/main/install.sh | bash
```

Что точно сохранится:
- `knowledge/index.md` и всё содержимое `knowledge/`
- `daily/`
- `~/.claude/projects/<id>/memory/` — это вообще не наша территория, мы туда не лезем
- Кастомные настройки в `.claude/settings.json` — мерджим только хуки `cwm-*`, остальное не трогаем

---

## Удаление

```bash
curl -sSL https://raw.githubusercontent.com/evkorzhavin/claude-wiki-memory/main/uninstall.sh | bash
```

Удалит хуки, скрипты, слэш-команды и записи `cwm-*` из `.claude/settings.json` твоего проекта. `knowledge/`, `daily/`, `reports/` оставит — это контент, не инфраструктура. Если хочешь снести и контент, uninstaller печатает точную команду `rm -rf` для копипаста.

---

## Кастомные пути

Установщик предполагает стандартный layout Claude Code. Если у тебя по-другому:

```bash
# Установить скрипты под XDG_DATA_HOME вместо ~/.claude/memory-scripts
CWM_SCRIPTS_DIR="$XDG_DATA_HOME/claude-wiki-memory" ./install.sh
```

Хуки понимают все `CWM_*` env vars из [`README.md`](README.md). Если меняешь `CWM_SCRIPTS_DIR`, хукам тоже нужно об этом знать — проще всего сделать shell-обёртку в `~/.claude/hooks/`, которая экспортирует переменную перед вызовом реального хука.

---

## Верификация

После установки, из директории проекта:

```bash
# 1. Хуки на месте
ls ~/.claude/hooks/cwm-*

# 2. Скрипты на месте
ls ~/.claude/memory-scripts/

# 3. Scaffold проекта на месте
ls knowledge/

# 4. Слэш-команды
ls ~/.claude/commands/{learn,remember,compile,flush-status}.md

# 5. settings.json правильный
python3 -c "import json; print(json.load(open('.claude/settings.json'))['hooks'].keys())"
```

Должно вывести `dict_keys(['SessionStart', 'SessionEnd', 'PreCompact'])`.

Затем открой Claude Code в проекте. Первая сессия покажет `Loading wiki memory...` в статус-баре. Инжектируемый контекст идёт в системный промпт — невидим тебе, но присутствует.

### Тест хука руками

```bash
echo '{"cwd":"'$(pwd)'"}' | python3 ~/.claude/hooks/cwm-session-start.py
```

Должен вернуться JSON вида `{"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": "..."}}`. Пусто — значит `knowledge/index.md` отсутствует или пуст.

### Тест flush руками

```bash
printf '**user**: hello\n**assistant**: hi\n' > /tmp/cwm-test-flush.md
python3 ~/.claude/memory-scripts/flush.py /tmp/cwm-test-flush.md test-session-1
ls daily/
tail -5 ~/.claude/memory-scripts/.state/flush.log
```

С `claude-agent-sdk` в `daily/<сегодня>.md` появится запись (или сессия будет признана незначимой — тогда `flush-ok` в логе). Без SDK — записи не будет, в логе `wrote ... (SDK not installed)`.
