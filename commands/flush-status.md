---
description: Проверить, как отрабатывает фоновый flush (что записано, что пропущено, что упало)
---

Пользователь хочет понять, работает ли вообще авто-захват сессий. Flush уходит в detached background, его stdout/stderr выкинут в `/dev/null` — единственный источник правды это `~/.claude/memory-scripts/.state/flush.log`.

## Что делать

1. **Показать последние 20 событий:**
   ```bash
   tail -20 ~/.claude/memory-scripts/.state/flush.log
   ```

   Формат: `<timestamp>  <session_id_8>  <status>  [detail]`. Возможные статусы:
   - `wrote` — успешно дописал в daily-лог
   - `flush-ok` — LLM решил, что сохранять нечего
   - `skip` (`dedup` / `empty-context`) — пропустил намеренно
   - `fail` — не удалось прочитать вход
   - `compile-spawn` — запустил compile (с причиной: `hour` или `backlog=N`)
   - `compile-skip` — не запустил compile (причина в detail)

2. **Подсчитать статистику за сегодня:**
   ```bash
   grep "$(date +%Y-%m-%d)" ~/.claude/memory-scripts/.state/flush.log | awk '{print $4}' | sort | uniq -c
   ```

3. **Если пользователь жалуется «daily-логи не появляются»** — пройтись по [docs/troubleshooting.md секции «Daily-логи не появляются»](docs/troubleshooting.md#daily-логи-не-появляются). Проверить:
   - `pip show claude-agent-sdk` — есть ли SDK
   - `cat ~/.claude/memory-scripts/.state/last-flush.json` — не съедает ли дедуп
   - `ls daily/` — есть ли вообще логи

4. **Если в логе много `compile-skip`** — объяснить причины:
   - `hour=N backlog=M` — ни один триггер не сработал. Норма для начала дня.
   - `lock-held` — другая компиляция уже идёт.
   - `already-compiled` — нечего делать.

Кратко. Не вываливать всё подряд.
