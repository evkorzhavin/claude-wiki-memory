#!/usr/bin/env python3
"""
claude-wiki-memory — Compile.

Transforms accumulated daily logs into structured knowledge articles in
knowledge/concepts/ and knowledge/connections/ via the Claude Agent SDK.

Runs automatically after the configured hour (default 22:00) when
flush.py detects a changed daily log, or manually via:

  python compile.py              # uncompiled logs only
  python compile.py --all        # recompile everything
  python compile.py --file daily/2026-04-10.md
  python compile.py --dry-run
"""
import argparse
import asyncio
import fcntl
import os
import sys
from pathlib import Path

os.environ["CWM_INVOKED_BY"] = "memory_compile"
os.environ["CLAUDE_INVOKED_BY"] = "memory_compile"

sys.path.insert(0, str(Path(__file__).parent))
from config import (
    DAILY_DIR, KNOWLEDGE_DIR, MAX_COMPILE_TURNS, PROJECT_ROOT,
    PROJECT_CONTEXT_FILES, STATE_DIR, LANGUAGE,
)
from utils import (
    today_str, now_iso, file_hash, load_state, save_state,
    read_all_wiki_content,
)

LOCK_FILE = STATE_DIR / ".compile.lock"


def get_uncompiled_logs(force_all: bool = False) -> list[Path]:
    state = load_state()
    compiled = state.get("compiled_hashes", {})
    logs = sorted(DAILY_DIR.glob("*.md"))
    if force_all:
        return logs
    return [
        p for p in logs
        if compiled.get(p.stem, "") != file_hash(p)
    ]


def load_project_context() -> str:
    parts = []
    for path in PROJECT_CONTEXT_FILES:
        if path.exists():
            try:
                lines = path.read_text(encoding="utf-8").splitlines()[:120]
                parts.append(f"## From {path.name}\n" + "\n".join(lines))
            except (OSError, UnicodeDecodeError):
                continue
    return "\n\n".join(parts)


COMPILE_PROMPT_EN = """You are the wiki compiler for this software project.
Your job: turn a daily conversation log into structured wiki articles.

## Rules

1. Extract 2-7 distinct concepts; each one deserves its own article.
2. Create articles in `concepts/` with YAML frontmatter:
   ```
   ---
   title: Concept name
   tags: [tag1, tag2]
   created: {date_str}
   updated: {date_str}
   sources: [daily/{date_str}.md]
   ---
   ```
3. If you spot non-obvious cross-cutting links, create an article in `connections/`.
4. Update existing articles when the new info amends them.
5. Update `index.md` — add new articles into existing sections.
6. Append a one-line entry to `log.md` describing what was compiled.

## CONSTRAINT
Work ONLY with files inside the wiki directory you are launched in.
Do NOT touch any files outside it.

## Linking
Use `[[wikilinks]]` to cross-reference articles.

## Project context
{project_context}

## Existing wiki
{existing_wiki}

## Daily log to compile ({date_str})
{log_content}

---
Begin. Use Read / Write / Edit only. Do not modify anything outside the wiki dir.
"""

COMPILE_PROMPT_RU = """Ты — компилятор wiki этого программного проекта.
Твоя задача: превратить дневной лог разговоров в структурированные статьи wiki.

## Правила

1. Извлеки 2-7 различных концепций — каждая заслуживает отдельной статьи.
2. Создавай статьи в `concepts/` с YAML frontmatter:
   ```
   ---
   title: Название концепции
   tags: [тег1, тег2]
   created: {date_str}
   updated: {date_str}
   sources: [daily/{date_str}.md]
   ---
   ```
3. Если видишь неочевидные связи между концепциями — статья в `connections/`.
4. Обновляй существующие статьи, если новая информация их дополняет.
5. Обнови `index.md` — добавь новые статьи в существующие секции.
6. Допиши строку в `log.md` о том, что было скомпилировано.

## ОГРАНИЧЕНИЕ
Работай ТОЛЬКО с файлами внутри wiki-директории, в которой ты запущен.
НЕ ТРОГАЙ файлы за её пределами.

## Ссылки
Используй `[[wikilinks]]` для связей между статьями.

## Контекст проекта
{project_context}

## Существующая wiki
{existing_wiki}

## Дневной лог для компиляции ({date_str})
{log_content}

---
Приступай. Используй только Read / Write / Edit. Не выходи за пределы wiki-директории.
"""


async def compile_log(log_path: Path, existing_wiki: str, project_context: str) -> bool:
    try:
        from claude_agent_sdk import query, ClaudeAgentOptions
    except ImportError:
        print("claude-agent-sdk is not installed; cannot compile.", file=sys.stderr)
        return False

    log_content = log_path.read_text(encoding="utf-8")
    date_str = log_path.stem

    template = COMPILE_PROMPT_RU if LANGUAGE.startswith("ru") else COMPILE_PROMPT_EN
    prompt = template.format(
        date_str=date_str,
        project_context=(project_context or "(none)")[:2000],
        existing_wiki=(existing_wiki or "(empty — first compilation)")[:8000],
        log_content=log_content,
    )

    # Snapshot for security: detect writes outside KNOWLEDGE_DIR
    import glob as glob_mod
    pre_files = set()
    for ext in ("*.ts", "*.tsx", "*.js", "*.json", "*.md", "*.py"):
        pre_files.update(glob_mod.glob(str(PROJECT_ROOT / "**" / ext), recursive=True))

    try:
        async for _ in query(
            prompt=prompt,
            options=ClaudeAgentOptions(
                allowed_tools=["Read", "Write", "Edit", "Glob", "Grep"],
                max_turns=MAX_COMPILE_TURNS,
                permission_mode="acceptEdits",
                cwd=str(KNOWLEDGE_DIR),
            ),
        ):
            pass
    except Exception as e:
        err_log = KNOWLEDGE_DIR / "compile-errors.log"
        err_log.parent.mkdir(parents=True, exist_ok=True)
        with open(err_log, "a", encoding="utf-8") as f:
            f.write(f"\n[{now_iso()}] Error compiling {date_str}: {e}\n")
        return False

    post_files = set()
    for ext in ("*.ts", "*.tsx", "*.js", "*.json", "*.md", "*.py"):
        post_files.update(glob_mod.glob(str(PROJECT_ROOT / "**" / ext), recursive=True))
    suspicious = [f for f in (post_files - pre_files) if str(KNOWLEDGE_DIR) not in f]
    if suspicious:
        err_log = KNOWLEDGE_DIR / "compile-errors.log"
        err_log.parent.mkdir(parents=True, exist_ok=True)
        with open(err_log, "a", encoding="utf-8") as f:
            f.write(f"\n[{now_iso()}] SECURITY: writes outside knowledge/: {suspicious}\n")

    return True


def main():
    parser = argparse.ArgumentParser(description="Compile daily logs into the wiki")
    parser.add_argument("--all", action="store_true", help="Recompile all logs")
    parser.add_argument("--file", type=str, help="Compile a specific daily log file")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be compiled")
    args = parser.parse_args()

    LOCK_FILE.parent.mkdir(parents=True, exist_ok=True)
    try:
        lock_fd = open(LOCK_FILE, "w")
        fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except (IOError, OSError):
        print("Another compile is already running. Exiting.")
        return

    try:
        if args.file:
            target = Path(args.file)
            if not target.is_absolute():
                target = PROJECT_ROOT / args.file
            logs = [target] if target.exists() else []
        else:
            logs = get_uncompiled_logs(force_all=args.all)

        if not logs:
            print("Nothing to compile.")
            return

        if args.dry_run:
            print(f"Would compile {len(logs)} log(s):")
            for log in logs:
                print(f"  - {log.name}")
            return

        print(f"Compiling {len(logs)} log(s)...")
        project_context = load_project_context()
        state = load_state()
        state.setdefault("compiled_hashes", {})

        for log_path in logs:
            print(f"  {log_path.name}...", end=" ", flush=True)
            existing = read_all_wiki_content()
            ok = asyncio.run(compile_log(log_path, existing, project_context))
            if ok:
                state["compiled_hashes"][log_path.stem] = file_hash(log_path)
                state["last_compile"] = now_iso()
                state["total_compiles"] = state.get("total_compiles", 0) + 1
                save_state(state)
                print("done")
            else:
                print("FAIL (see compile-errors.log)")
        print("Done.")
    finally:
        fcntl.flock(lock_fd, fcntl.LOCK_UN)
        lock_fd.close()
        if LOCK_FILE.exists():
            LOCK_FILE.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
