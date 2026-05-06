# Решение проблем

Если что-то сломалось — иди сверху вниз. Большинство проблем — install-time и всплывают на первой сессии. Многое теперь видно через `/flush-status` или `tail -20 ~/.claude/memory-scripts/.state/flush.log`.

---

## Wiki не грузится на старте сессии

**Симптом:** открываю Claude Code, агент будто не знает о проекте.

### 1. Хук установлен

```bash
ls -la ~/.claude/hooks/cwm-session-start.py
```

Должен существовать и быть исполняемым. Если нет:

```bash
curl -sSL https://raw.githubusercontent.com/evkorzhavin/claude-wiki-memory/main/install.sh | bash
```

### 2. Хук зарегистрирован в settings.json

```bash
cat .claude/settings.json | python3 -c "import json,sys; print(json.load(sys.stdin)['hooks'].get('SessionStart'))"
```

Должно вывести список с командой, указывающей на `cwm-session-start.py`. Пусто — перезапусти установщик.

### 3. index.md существует и не пуст

```bash
ls -la knowledge/index.md
wc -c knowledge/index.md
```

Если 0 — хук намеренно тихо выходит. Напиши хоть что-то в `index.md`.

### 4. Хук срабатывает руками

```bash
echo '{"cwd":"'$(pwd)'"}' | python3 ~/.claude/hooks/cwm-session-start.py
```

Должен быть JSON в stdout с `hookSpecificOutput`. Пусто — не нашёл `index.md` в `cwd`.

### 5. cwd на старте сессии — твой проект

Если открыл Claude Code из родительской директории — `cwd` будет не твой проект. Либо `export CWM_PROJECT_ROOT=/путь/к/проекту`, либо открывай Claude Code изнутри проекта.

---

## Контекст сессии содержит «WARNING: index has overflowed»

**Симптом:** агент в первом ответе говорит что-то про обрезанный индекс.

Это **намеренное** поведение, не баг. Твой `knowledge/index.md` перерос `CWM_MAX_INDEX_CHARS` (8000 по умолчанию). Хук обрезал head-slice'ом и видимо предупредил агента.

Что делать (по убыванию приоритета):

1. **Сократи однострочники** в `index.md`. Цель — одна строка ≈ одна концепция, без воды.
2. **Перенеси детали в `concepts/`.** Если в индексе развёрнутый абзац — это место для статьи.
3. **Подними лимит** — `export CWM_MAX_INDEX_CHARS=12000` в `.bashrc`. Цена: занимаешь больше места в системном промпте каждой сессии.

---

## Daily-логи не появляются

**Симптом:** работаю часами, закрываю сессии, `daily/` пустой.

### 0. Сначала глянь flush.log

```bash
tail -20 ~/.claude/memory-scripts/.state/flush.log
# или просто
/flush-status
```

Если пусто — хук не запускается. Шаг 1.
Если строки `flush-ok no-content` — LLM считает разговоры неважными. Норма для коротких сессий.
Если `skip dedup` — подряд несколько flush'ей одной сессии, второй отбросило. Подожди 60 секунд и попробуй снова.
Если `fail` — детали в строке.

### 1. SessionEnd хук зарегистрирован

```bash
cat .claude/settings.json | python3 -c "import json,sys; print(json.load(sys.stdin)['hooks'].get('SessionEnd'))"
```

### 2. claude-agent-sdk установлен

```bash
pip show claude-agent-sdk
```

Без него `flush.py` сохраняет сырой фрагмент — но только если хук вообще доходит до запуска.

### 3. Хук дошёл до flush.py

```bash
printf '**user**: hello\n**assistant**: hi\n' > /tmp/test-flush.md
python3 ~/.claude/memory-scripts/flush.py /tmp/test-flush.md test-session-1
ls daily/
```

Если `daily/<сегодня>.md` появился — скрипт работает. Проблема была в том, что хук до него не дошёл. Смотри логи Claude Code (он показывает ошибки хуков в статус-баре).

### 4. Хук вышел рано

Типичные причины:
- `transcript_path` пустой во входе хука (известный edge case Claude Code на `PreCompact`).
- `CWM_MIN_TURNS_SESSION_END=1` не достигнут — нужен хотя бы один turn.

---

## Compile падает

**Симптом:** `/compile` или ручной запуск возвращает «FAIL» либо тихо ничего не делает.

### 1. compile-errors.log

```bash
cat knowledge/compile-errors.log
```

Сюда падают все ошибки и SECURITY-нарушения.

### 2. Лок застрял

Если предыдущий compile упал, лок мог не отпуститься:

```bash
ls -la ~/.claude/memory-scripts/.state/.compile.lock
```

Уверен, что compile не запущен:

```bash
rm ~/.claude/memory-scripts/.state/.compile.lock
```

### 3. state.json говорит «уже скомпилировано»

```bash
cat ~/.claude/memory-scripts/.state/state.json
```

Если `compiled_hashes` содержит дату с совпадающим хешем — compile считает себя свободным. Принудительно:

```bash
python3 ~/.claude/memory-scripts/compile.py --file daily/<дата>.md
```

### 4. SECURITY-нарушение

```bash
grep SECURITY knowledge/compile-errors.log
```

LLM попытался писать вне директории wiki. Compile всё равно прошёл, но стоит:
1. Глянуть, что записалось снаружи.
2. Откатить, если не своё.
3. Если повторяется — ужесточи системный промпт в `compile.py`.

---

## Compile регрессировал руками доведённую статью

**Симптом:** статья в `concepts/` стала глупее или потеряла важные нюансы после прогона compile.

Защиты на будущее:

### Курируемые блоки

Оборачивай ключевые куски статьи:

```markdown
<!-- curated:start -->
Этот абзац compile не тронет. Если LLM попытается его «отредактировать»,
пост-обработка восстановит дословно. Если файл удалён — куски вернутся
как stub.
<!-- curated:end -->
```

Гранулярность — твоя. Можешь обернуть один абзац, можешь всю статью.

### Режим pending

Если ты руками довёл много статей и не хочешь, чтобы compile вообще их трогал:

```bash
python3 ~/.claude/memory-scripts/compile.py --pending
# или
export CWM_COMPILE_PENDING=1
```

Все правки идут в `knowledge/_pending/`. Логи **не** помечаются как обработанные. Смотришь diff, сливаешь руками — после этого можно перезапустить без флага, чтобы зафиксировать.

### Откатить уже произошедшее

```bash
git diff knowledge/concepts/<статья>.md
git checkout knowledge/concepts/<статья>.md  # вернуть из git
```

И обернуть восстановленные куски в `curated:start` / `curated:end`, чтобы это не повторилось.

---

## Compile не запускается автоматически

**Симптом:** работаю днём/утром, daily-логи копятся, статьи не обновляются.

С версии 0.2 триггеров два, и достаточно одного:

- **Время** — после 22:00 (`CWM_COMPILE_AFTER_HOUR`)
- **Бэклог** — ≥3 нескомпилированных лога (`CWM_COMPILE_BACKLOG_THRESHOLD`)

Если ни один не сработал — `/flush-status` покажет `compile-skip hour=14 backlog=2`. Это норма: рабочий день в самом разгаре, логов мало.

Что делать:
- **Запусти руками:** `/compile`
- **Снизь порог:** `export CWM_COMPILE_BACKLOG_THRESHOLD=2`
- **Сдвинь время:** `export CWM_COMPILE_AFTER_HOUR=18`

---

## Рекурсия: хуки запускают друг друга бесконечно

**Симптом:** что-то крутится вечно, сессия зависает.

Recursion guard — `CWM_INVOKED_BY` (и legacy `CLAUDE_INVOKED_BY`). Каждый скрипт, зовущий `claude-agent-sdk`, ставит её; каждый хук проверяет. Если ты патчил хуки и забыл проверку — можно развалить систему.

```bash
# Восстановить оригиналы:
curl -sSL https://raw.githubusercontent.com/evkorzhavin/claude-wiki-memory/main/install.sh | bash
```

Если уже залипло:

```bash
ps aux | grep -E "flush\.py|compile\.py"
pkill -f "flush.py|compile.py"
```

Потом разберись, что именно своё ломало защиту.

---

## Lint выдаёт миллион ошибок

**Симптом:** сотни битых ссылок, сирот, малых статей.

Это нормально на ранних стадиях. Wiki вырастает за недели. Не пытайся починить всё сразу — по одной проверке за раз:

```bash
python3 ~/.claude/memory-scripts/lint.py --structural-only
```

Порядок, который рекомендую:
1. **Битые ссылки** — починить или удалить. В steady state должно быть 0.
2. **Малые статьи** — стабы. Раскрыть или удалить.
3. **Устаревшие статьи** — перезапустить compile, починится автоматически.
4. **Нескомпилированные логи** — запустить compile.
5. **Сироты** — обычно норма. Свежесозданная концепция, не дошедшая до индекса. Добавь в `index.md`.
6. **Отсутствующие back-links** — педантично. Адресуй, только если реально пользуешься графом.
7. **Противоречия** (LLM) — прочитай отчёт, реши, какая версия верна.

---

## Где всё лежит — на случай если надо снести

```
~/.claude/hooks/cwm-*.py                              ← хуки
~/.claude/memory-scripts/                             ← движок
~/.claude/memory-scripts/.state/                      ← состояние
~/.claude/memory-scripts/.state/flush.log             ← наблюдаемость flush
~/.claude/commands/{learn,remember,compile,flush-status}.md  ← слэш-команды

<project>/.claude/settings.json                       ← регистрация хуков
<project>/knowledge/                                  ← контент wiki (в git)
<project>/knowledge/_pending/                         ← (опционально) драфты compile
<project>/daily/                                      ← сырые транскрипты
<project>/reports/                                    ← отчёты lint

/tmp/cwm_flush_*.md, /tmp/cwm_compact_*.md            ← in-flight tempfiles
```

Полный wipe и переустановка:

```bash
curl -sSL https://raw.githubusercontent.com/evkorzhavin/claude-wiki-memory/main/uninstall.sh | bash
rm -rf knowledge daily reports
curl -sSL https://raw.githubusercontent.com/evkorzhavin/claude-wiki-memory/main/install.sh | bash
```
