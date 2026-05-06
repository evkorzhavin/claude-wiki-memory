#!/usr/bin/env python3
"""
claude-wiki-memory — Compile.

Transforms accumulated daily logs into structured knowledge articles via
the Claude Agent SDK. Two safety mechanisms protect curated text:

  1. Curated blocks. Any region inside an existing concepts/*.md or
     connections/*.md article wrapped in:

         <!-- curated:start -->
         ... your hand-written content ...
         <!-- curated:end -->

     is restored verbatim after the LLM finishes editing. Use this for
     paragraphs you've polished and don't want compile to regress.

  2. Pending review (CWM_COMPILE_PENDING=1). When set, all writes go to
     concepts/_pending/ and connections/_pending/ instead of the main
     directories. You then diff and merge by hand. Recommended once the
     wiki passes ~10 articles.

Run modes:

  python compile.py              # uncompiled logs only
  python compile.py --all        # recompile every log
  python compile.py --file daily/2026-04-10.md
  python compile.py --dry-run    # show what would be compiled
  python compile.py --pending    # force pending mode for this run
"""
import argparse
import asyncio
import fcntl
import os
import re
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
CURATED_RE = re.compile(
    r"<!--\s*curated:start\s*-->(.*?)<!--\s*curated:end\s*-->",
    re.DOTALL,
)


def get_uncompiled_logs(force_all: bool = False) -> list[Path]:
    state = load_state()
    compiled = state.get("compiled_hashes", {})
    logs = sorted(DAILY_DIR.glob("*.md"))
    if force_all:
        return logs
    return [p for p in logs if compiled.get(p.stem, "") != file_hash(p)]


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


def snapshot_curated_blocks(root: Path) -> dict[Path, list[str]]:
    """Collect all `<!-- curated:start --> ... <!-- curated:end -->` regions
    from every wiki article so they can be restored after the LLM edits."""
    snapshot: dict[Path, list[str]] = {}
    for f in root.rglob("*.md"):
        try:
            text = f.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        blocks = CURATED_RE.findall(text)
        if blocks:
            snapshot[f] = blocks
    return snapshot


def restore_curated_blocks(snapshot: dict[Path, list[str]]) -> int:
    """For every file the snapshot remembers, replace the i-th curated
    region in the new content with the i-th remembered region (in order)."""
    restored = 0
    for path, original_blocks in snapshot.items():
        if not path.exists():
            # File was deleted by compile — recreate it as a stub holding
            # only the curated blocks so nothing is lost.
            stub = "\n\n".join(
                f"<!-- curated:start -->{b}<!-- curated:end -->"
                for b in original_blocks
            )
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(stub + "\n", encoding="utf-8")
            restored += len(original_blocks)
            continue

        text = path.read_text(encoding="utf-8")
        new_blocks = CURATED_RE.findall(text)
        if len(new_blocks) >= len(original_blocks):
            # Replace each curated region in order with the original.
            i = 0
            def _swap(m):
                nonlocal i
                if i < len(original_blocks):
                    out = f"<!-- curated:start -->{original_blocks[i]}<!-- curated:end -->"
                    i += 1
                    return out
                return m.group(0)
            text = CURATED_RE.sub(_swap, text)
            path.write_text(text, encoding="utf-8")
            restored += i
        else:
            # The LLM dropped some curated blocks. Append the missing ones
            # at the end so nothing is silently lost.
            missing = original_blocks[len(new_blocks):]
            tail = "\n\n" + "\n\n".join(
                f"<!-- curated:start -->{b}<!-- curated:end -->" for b in missing
            )
            path.write_text(text + tail, encoding="utf-8")
            restored += len(missing) + len(new_blocks)
    return restored


COMPILE_PROMPT_EN = """You are the wiki compiler for this software project.
Your job: turn a daily conversation log into structured wiki articles.

## Hard rules

1. Extract 2-7 distinct concepts; each one deserves its own article.
2. Articles in `concepts/` use this YAML frontmatter:
   ```
   ---
   title: Concept name
   tags: [tag1, tag2]
   created: {date_str}
   updated: {date_str}
   sources: [daily/{date_str}.md]
   ---
   ```
3. Cross-cutting links go in `connections/`.
4. Update existing articles when the new info amends them.
5. Update `index.md` — add new articles into existing sections.
6. Append a one-line entry to `log.md` describing what was compiled.

## CURATED BLOCKS — DO NOT TOUCH
If you see this pattern in any file:

    <!-- curated:start -->
    ...anything...
    <!-- curated:end -->

KEEP IT VERBATIM. Don't edit, don't reformat, don't reorder. The post-compile
pass will restore them anyway, but respecting them keeps your edits clean.

## Scope
Work ONLY with files inside the directory you're launched in.
Use `[[wikilinks]]` for cross-references.

## Project context
{project_context}

## Existing wiki
{existing_wiki}

## Daily log to compile ({date_str})
{log_content}

---
Begin. Use Read / Write / Edit only.
"""

COMPILE_PROMPT_RU = """Ты — компилятор wiki этого проекта. Задача: превратить
дневной лог разговоров в структурированные статьи wiki.

## Жёсткие правила

1. Извлеки 2–7 разных концепций; каждая — отдельная статья.
2. Статьи в `concepts/` оформляй с YAML frontmatter:
   ```
   ---
   title: Название концепции
   tags: [тег1, тег2]
   created: {date_str}
   updated: {date_str}
   sources: [daily/{date_str}.md]
   ---
   ```
3. Сквозные связи — в `connections/`.
4. Обновляй существующие статьи, если новая информация их дополняет.
5. Обнови `index.md` — добавь новые статьи в существующие разделы.
6. Допиши одну строку в `log.md` о том, что было скомпилировано.

## КУРИРУЕМЫЕ БЛОКИ — НЕ ТРОГАЙ
Если видишь такой паттерн в файле:

    <!-- curated:start -->
    ...что угодно...
    <!-- curated:end -->

ОСТАВЬ КАК ЕСТЬ. Не редактируй, не переформатируй, не переставляй. Пост-обработка
всё равно их восстановит, но если ты их не трогаешь — твои правки выглядят чище.

## Область
Работай ТОЛЬКО с файлами внутри директории, в которой ты запущен.
Используй `[[wikilinks]]` для ссылок.

## Контекст проекта
{project_context}

## Существующая wiki
{existing_wiki}

## Дневной лог ({date_str})
{log_content}

---
Приступай. Только Read / Write / Edit.
"""


def get_target_dir(pending_mode: bool) -> Path:
    if pending_mode:
        target = KNOWLEDGE_DIR / "_pending"
        target.mkdir(parents=True, exist_ok=True)
        (target / "concepts").mkdir(exist_ok=True)
        (target / "connections").mkdir(exist_ok=True)
        return target
    return KNOWLEDGE_DIR


async def compile_log(log_path: Path, existing_wiki: str, project_context: str,
                      pending_mode: bool) -> bool:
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

    target_dir = get_target_dir(pending_mode)
    curated_snapshot = snapshot_curated_blocks(target_dir)

    # Defence-in-depth: snapshot ALL files outside target before/after.
    import glob as glob_mod
    pre = set()
    for ext in ("*.ts", "*.tsx", "*.js", "*.json", "*.md", "*.py"):
        pre.update(glob_mod.glob(str(PROJECT_ROOT / "**" / ext), recursive=True))

    try:
        async for _ in query(
            prompt=prompt,
            options=ClaudeAgentOptions(
                allowed_tools=["Read", "Write", "Edit", "Glob", "Grep"],
                max_turns=MAX_COMPILE_TURNS,
                permission_mode="acceptEdits",
                cwd=str(target_dir),
            ),
        ):
            pass
    except Exception as e:
        err_log = KNOWLEDGE_DIR / "compile-errors.log"
        err_log.parent.mkdir(parents=True, exist_ok=True)
        with open(err_log, "a", encoding="utf-8") as f:
            f.write(f"\n[{now_iso()}] Error compiling {date_str}: {e}\n")
        return False

    # Restore curated blocks the LLM may have stomped on.
    if curated_snapshot:
        restored = restore_curated_blocks(curated_snapshot)
        if restored:
            print(f"  [curated: {restored} block(s) restored]", end=" ", flush=True)

    # Security check: anything written outside target_dir?
    post = set()
    for ext in ("*.ts", "*.tsx", "*.js", "*.json", "*.md", "*.py"):
        post.update(glob_mod.glob(str(PROJECT_ROOT / "**" / ext), recursive=True))
    suspicious = [f for f in (post - pre) if str(target_dir) not in f]
    if suspicious:
        err_log = KNOWLEDGE_DIR / "compile-errors.log"
        err_log.parent.mkdir(parents=True, exist_ok=True)
        with open(err_log, "a", encoding="utf-8") as f:
            f.write(f"\n[{now_iso()}] SECURITY: writes outside target: {suspicious}\n")

    return True


def main():
    parser = argparse.ArgumentParser(description="Compile daily logs into the wiki")
    parser.add_argument("--all", action="store_true", help="Recompile all logs")
    parser.add_argument("--file", type=str, help="Compile a specific daily log file")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be compiled")
    parser.add_argument("--pending", action="store_true",
                        help="Write to knowledge/_pending/ instead of the main wiki")
    args = parser.parse_args()

    pending_mode = args.pending or os.environ.get("CWM_COMPILE_PENDING") == "1"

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
            print(f"Would compile {len(logs)} log(s)" +
                  (" → _pending/" if pending_mode else "") + ":")
            for log in logs:
                print(f"  - {log.name}")
            return

        mode_label = " [PENDING REVIEW MODE]" if pending_mode else ""
        print(f"Compiling {len(logs)} log(s){mode_label}...")
        project_context = load_project_context()
        state = load_state()
        state.setdefault("compiled_hashes", {})

        for log_path in logs:
            print(f"  {log_path.name}...", end=" ", flush=True)
            existing = read_all_wiki_content()
            ok = asyncio.run(compile_log(log_path, existing, project_context, pending_mode))
            if ok:
                # In pending mode, do NOT mark the log as compiled — it still
                # needs human review and merge from _pending/ to the real wiki.
                if not pending_mode:
                    state["compiled_hashes"][log_path.stem] = file_hash(log_path)
                    state["last_compile"] = now_iso()
                    state["total_compiles"] = state.get("total_compiles", 0) + 1
                    save_state(state)
                print("done")
            else:
                print("FAIL (see compile-errors.log)")

        if pending_mode:
            print(f"\nReview drafts at: {KNOWLEDGE_DIR / '_pending'}")
            print("Once merged, re-run without --pending to mark logs as compiled.")
        else:
            print("Done.")
    finally:
        fcntl.flock(lock_fd, fcntl.LOCK_UN)
        lock_fd.close()
        if LOCK_FILE.exists():
            LOCK_FILE.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
