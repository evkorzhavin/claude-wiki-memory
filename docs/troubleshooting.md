# Решение проблем

Если что-то сломалось — иди сверху вниз. Большинство проблем — install-time и всплывают на первой сессии.

---

## Wiki не грузится на старте сессии

**Симптом:** открываю Claude Code, и агент будто не знает о моём проекте.

### Проверка 1: хук установлен

```bash
ls -la ~/.claude/hooks/cwm-session-start.py
```

Должен существовать и быть исполняемым. Если нет:

```bash
curl -sSL https://raw.githubusercontent.com/evkorzhavin/claude-wiki-memory/main/install.sh | bash
```

### Проверка 2: хук зарегистрирован

```bash
cat .claude/settings.json | python3 -c "import json,sys; print(json.load(sys.stdin)['hooks'].get('SessionStart'))"
```

Должно вывести список с командой, указывающей на `cwm-session-start.py`. Если пусто или отсутствует — перезапусти установщик.

### Проверка 3: index.md существует и не пуст

```bash
ls -la knowledge/index.md
wc -c knowledge/index.md
```

Если `wc -c` показывает 0 — хук выходит молча (намеренно). Напиши что-нибудь в `index.md`.

### Проверка 4: хук реально срабатывает

Открой новую сессию и запусти:

```bash
~/.claude/hooks/cwm-session-start.py < /dev/null
```

Должен увидеть JSON в stdout с `"hookSpecificOutput"`. Если ничего не выводится — хук молча выходит, скорее всего нет `index.md` в `cwd`.

### Проверка 5: cwd на старте сессии — это твой проект

Если ты открыл Claude Code из родительской директории — `cwd` будет не твой проект. Либо установи `CWM_PROJECT_ROOT` в окружении, либо открывай Claude Code изнутри проекта.

---

## Daily-логи не появляются

**Симптом:** работаю часами, закрываю сессии, а `daily/` пустой.

### Проверка 1: SessionEnd хук зарегистрирован

```bash
cat .claude/settings.json | python3 -c "import json,sys; print(json.load(sys.stdin)['hooks'].get('SessionEnd'))"
```

### Проверка 2: claude-agent-sdk установлен

```bash
pip show claude-agent-sdk
```

Без него `flush.py` откатывается к сохранению сырого фрагмента — но только если действительно срабатывает. Попробуй вызвать его напрямую:

```bash
echo "**user**: hello\n**assistant**: hi" > /tmp/test_flush.md
python3 ~/.claude/memory-scripts/flush.py /tmp/test_flush.md test_session_id
ls daily/
```

Если `daily/<сегодня>.md` появился — скрипт работает, проблема в том, что хук до него не доходит.

### Проверка 3: dedup съедает flush'ы

```bash
cat ~/.claude/memory-scripts/.state/last-flush.json
```

Если одна и та же session_id повторяется — возможно, ты триггеришь много flush'ей в окне 60 секунд. Увеличь `CWM_FLUSH_DEDUP_SECONDS` или закрывай-открывай сессии менее агрессивно.

### Проверка 4: хук вышел рано

Типичные причины:
- `transcript_path` был пустым во входе хука. (Известный edge case Claude Code для `PreCompact`.) Проявляется как silent no-op.
- `MIN_TURNS_SESSION_END=1` не достигнут — нужен хотя бы один turn. Почти всегда верно, но если сделал один tool call и закрыл — может не выполниться.

### Проверка 5: Claude Code не запускал хук вообще

Посмотри логи самого Claude Code. Харнес обычно показывает ошибки хуков. Если хуки запустились, но `flush.py` быстро вышел — добавь `print` стейтменты в `session-end.py` и проверь `~/.claude/logs/` (или куда твой харнес пишет).

---

## Compile падает

**Симптом:** `compile.py` возвращает «FAIL (см. compile-errors.log)» или работает, но статьи не появляются.

### Проверка 1: лог ошибок

```bash
cat knowledge/compile-errors.log
```

Сюда попадает каждый сбой.

### Проверка 2: лок-файл застрял

Если предыдущий compile упал, лок мог не освободиться:

```bash
ls -la ~/.claude/memory-scripts/.state/.compile.lock
```

Если он есть и ты уверен, что compile не работает:

```bash
rm ~/.claude/memory-scripts/.state/.compile.lock
```

### Проверка 3: state.json говорит «уже скомпилировано»

```bash
cat ~/.claude/memory-scripts/.state/state.json
```

Если `compiled_hashes` содержит дату и хеш совпадает — compile считает, что закончил. Принудительная перекомпиляция:

```bash
python3 ~/.claude/memory-scripts/compile.py --file daily/<дата>.md
```

### Проверка 4: агент писал вне knowledge/

```bash
grep SECURITY knowledge/compile-errors.log
```

Если тут есть записи — LLM пытался редактировать файлы вне директории wiki, несмотря на ограничение. Compile всё равно прошёл, но стоит:
1. Проверить, что было записано вне (вероятно, мелочь или непреднамеренное).
2. Откатить, если нужно.
3. Ужесточить system prompt в `compile.py`, если это повторяется.

---

## Рекурсия: хуки запускают друг друга бесконечно

**Симптом:** что-то крутится вечно, или сессия зависает.

Recursion guard — `CWM_INVOKED_BY` (и legacy `CLAUDE_INVOKED_BY`). Каждый скрипт, который вызывает `claude-agent-sdk`, ставит его; каждый хук проверяет. Если ты патчил хуки и забыл проверку — можешь развалить систему.

```bash
# Восстановить оригиналы:
curl -sSL https://raw.githubusercontent.com/evkorzhavin/claude-wiki-memory/main/install.sh | bash
```

Если система прямо сейчас залипла:

```bash
# Найти runaway flush/compile:
ps aux | grep -E "flush\.py|compile\.py"
# Прибить всех:
pkill -f "flush.py|compile.py"
```

Потом разберись, почему: ты кастомизировал хуки? Откати правки и добавляй их инкрементально, тестируя guard на каждом шаге.

---

## Lint выдаёт миллион ошибок

**Симптом:** сотни битых ссылок / сирот / малых статей.

Это нормально на ранних стадиях. Wiki выращивается из daily-логов недели. Не пытайся починить всё сразу — бери по одной проверке за раз:

```bash
# Бесплатные структурные — начни тут.
python3 ~/.claude/memory-scripts/lint.py --structural-only
```

Порядок, который рекомендую:
1. **Битые ссылки** — починить или удалить. В steady state должно быть 0.
2. **Малые статьи** — это стабы. Раскрыть или удалить.
3. **Устаревшие статьи** — перезапустить compile. Должно починиться автоматически.
4. **Нескомпилированные логи** — запустить compile.
5. **Страницы-сироты** — обычно ок. Статья без входящих ссылок может быть просто свежесозданной концепцией, до которой не дошёл индекс. Добавь ссылку в `index.md`.
6. **Отсутствующие back-links** — педантично. Адресуй, только если реально пользуешься графом.
7. **Противоречия** (LLM проверка) — прочитай отчёт, реши, какая версия правильная, обнови или удали.

---

## Память слишком шумная / собирает мусор

**Симптом:** твой auto-memory `MEMORY.md` забит странными захватами.

Auto-memory под `~/.claude/projects/<id>/memory/` *не* захватывается этой системой автоматически — он принадлежит самому харнесу Claude Code. Если там появляется мусор — это пишет харнес, не мы.

Что эта система реально пишет:
- `knowledge/daily/<дата>.md` — авто-захваченные саммари разговоров через flush.
- `knowledge/concepts/*.md` — синтезированные статьи через compile.

Если они шумные:

1. **Ужесточи flush prompt.** Открой `~/.claude/memory-scripts/flush.py`, найди шаблон `FLUSH_PROMPT_*`, сделай инструкцию «если ничего важного — верни FLUSH_OK» агрессивнее.
2. **Подними порог.** `CWM_MIN_TURNS_PRE_COMPACT=10` режет мелкие захваты.
3. **Компилируй реже.** `CWM_COMPILE_AFTER_HOUR=23` или поставь значение, которое никогда не срабатывает (`99`), и запускай compile вручную.

---

## Где всё лежит — на случай если надо снести

```
~/.claude/hooks/cwm-*.py                              ← хуки
~/.claude/memory-scripts/                             ← движок
~/.claude/memory-scripts/.state/                      ← состояние (хеши compile, dedup)
~/.claude/commands/{learn,remember}.md                ← slash-команды

<project>/.claude/settings.json                       ← регистрация хуков
<project>/knowledge/                                  ← контент wiki (в git)
<project>/daily/                                      ← сырые транскрипты
<project>/reports/                                    ← отчёты lint

/tmp/cwm_flush_*.md, /tmp/cwm_compact_*.md            ← in-flight tempfiles (auto-deleted)
```

Полный wipe и переустановка:

```bash
curl -sSL https://raw.githubusercontent.com/evkorzhavin/claude-wiki-memory/main/uninstall.sh | bash
rm -rf knowledge daily reports
curl -sSL https://raw.githubusercontent.com/evkorzhavin/claude-wiki-memory/main/install.sh | bash
```
