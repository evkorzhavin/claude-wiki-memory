#!/usr/bin/env python3
"""
claude-wiki-memory — Flush.

Spawned by session-end and pre-compact hooks as a detached background
process. Calls the Claude Agent SDK to extract key facts from a chunk of
conversation and appends them to the day's daily log. Optionally triggers
the compiler when the day's log changes after a configurable hour.

Usage: python flush.py <context_file> <session_id>
"""
import asyncio
import fcntl
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

# Set BEFORE any Claude SDK imports to prevent recursive hook firing.
os.environ["CWM_INVOKED_BY"] = "memory_flush"
os.environ["CLAUDE_INVOKED_BY"] = "memory_flush"

sys.path.insert(0, str(Path(__file__).parent))
from config import (
    DAILY_DIR, FLUSH_DEDUP_SECONDS, MAX_FLUSH_TURNS,
    COMPILE_AFTER_HOUR, SCRIPTS_DIR, STATE_DIR, LANGUAGE,
)
from utils import (
    today_str, file_hash, load_last_flush, save_last_flush,
    load_state, get_daily_log_path,
)


def should_skip_flush(session_id: str) -> bool:
    last = load_last_flush()
    return (time.time() - last.get(session_id, 0)) < FLUSH_DEDUP_SECONDS


def record_flush(session_id: str):
    last = load_last_flush()
    last[session_id] = time.time()
    if len(last) > 50:
        last = dict(sorted(last.items(), key=lambda x: x[1], reverse=True)[:50])
    save_last_flush(last)


def create_daily_template(path: Path):
    date_str = path.stem
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"# Daily log — {date_str}\n\n"
        f"Auto-captured fragments from Claude Code sessions.\n\n---\n\n",
        encoding="utf-8",
    )


FLUSH_PROMPT_EN = """You are the memory system for a software project.
Analyze the conversation fragment below and extract ONLY what is worth remembering.

If nothing is important, reply with EXACTLY one word: FLUSH_OK

If there is something to remember, reply in this structured format:

### Context
1-2 sentences on what was discussed

### Key decisions
- decision 1
- decision 2

### Problems discovered
- problem and how it was resolved

### Lessons
- new things learned about the project

### Actions
- what was done / what still needs doing

---

CONVERSATION FRAGMENT:

{context}
"""

FLUSH_PROMPT_RU = """Ты — система памяти программного проекта.
Проанализируй фрагмент разговора ниже и извлеки ТОЛЬКО то, что стоит запомнить.

Если ничего важного нет — верни РОВНО одно слово: FLUSH_OK

Если есть важное — верни структурированный блок:

### Контекст
1-2 предложения о том, что обсуждалось

### Ключевые решения
- решение 1
- решение 2

### Обнаруженные проблемы
- проблема и как её решили

### Уроки
- что нового узнали о проекте

### Действия
- что сделано / что ещё нужно сделать

---

ФРАГМЕНТ РАЗГОВОРА:

{context}
"""


async def flush_with_claude(context: str) -> str:
    try:
        from claude_agent_sdk import query, ClaudeAgentOptions
    except ImportError:
        # SDK missing — fall back to raw capture so users without it still get value.
        return f"### Raw context (SDK not installed)\n\n{context[:3000]}"

    template = FLUSH_PROMPT_RU if LANGUAGE.startswith("ru") else FLUSH_PROMPT_EN
    prompt = template.format(context=context)

    try:
        parts = []
        async for event in query(
            prompt=prompt,
            options=ClaudeAgentOptions(
                allowed_tools=[],
                max_turns=MAX_FLUSH_TURNS,
            ),
        ):
            if hasattr(event, "content"):
                for block in event.content:
                    if hasattr(block, "text"):
                        parts.append(block.text)
        return "".join(parts).strip()
    except Exception as e:
        return f"### Raw context (SDK error: {e})\n\n{context[:3000]}"


def maybe_trigger_compile():
    """Spawn compile.py if past compile-hour and today's log changed."""
    if datetime.now().hour < COMPILE_AFTER_HOUR:
        return

    daily_path = get_daily_log_path()
    if not daily_path.exists():
        return

    state = load_state()
    last = state.get("compiled_hashes", {}).get(today_str(), "")
    if file_hash(daily_path) == last:
        return

    lock_file = STATE_DIR / ".compile.lock"
    try:
        fd = open(lock_file, "w")
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        fd.close()
    except (IOError, OSError):
        return

    compile_script = SCRIPTS_DIR / "compile.py"
    if not compile_script.exists():
        return

    env = os.environ.copy()
    env["CWM_INVOKED_BY"] = "memory_compile"
    subprocess.Popen(
        [sys.executable, str(compile_script)],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )


def main():
    if len(sys.argv) < 3:
        print("Usage: flush.py <context_file> <session_id>", file=sys.stderr)
        sys.exit(1)

    context_file = Path(sys.argv[1])
    session_id = sys.argv[2]

    if should_skip_flush(session_id):
        if context_file.exists():
            context_file.unlink()
        sys.exit(0)

    if not context_file.exists():
        sys.exit(1)
    try:
        context = context_file.read_text(encoding="utf-8")
    finally:
        if context_file.exists():
            context_file.unlink()
    if not context.strip():
        sys.exit(0)

    result = asyncio.run(flush_with_claude(context))
    if not result or result.strip().upper() == "FLUSH_OK":
        record_flush(session_id)
        return

    daily_path = get_daily_log_path()
    if not daily_path.exists():
        create_daily_template(daily_path)

    timestamp = datetime.now().strftime("%H:%M")
    entry = f"\n## {timestamp} — Session {session_id[:8]}\n\n{result}\n\n---\n"

    with open(daily_path, "a", encoding="utf-8") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            f.write(entry)
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)

    record_flush(session_id)
    maybe_trigger_compile()


if __name__ == "__main__":
    main()
