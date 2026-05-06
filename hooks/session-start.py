#!/usr/bin/env python3
"""
claude-wiki-memory — SessionStart hook.

Reads the project's wiki index and injects it into Claude Code's session
context. Pure I/O, no API calls, runs in <1 sec.

Behaviour when index.md exceeds CWM_MAX_INDEX_CHARS:
  * The full content is NEVER silently truncated.
  * A WARNING block is prepended to the injected context, telling the
    LLM (and the user, via the visible system prompt) that the wiki has
    grown past the safe limit and the reader is seeing only a head slice.
  * A short remediation hint is included.

Project root resolution order:
  1. CWM_PROJECT_ROOT env var
  2. cwd field from hook stdin payload
  3. Current working directory
"""
import json
import os
import sys
from pathlib import Path

MAX_CHARS = int(os.environ.get("CWM_MAX_INDEX_CHARS", "8000"))


def resolve_project_root(hook_input: dict) -> Path:
    env_root = os.environ.get("CWM_PROJECT_ROOT")
    if env_root:
        return Path(env_root)
    cwd = hook_input.get("cwd")
    if cwd:
        return Path(cwd)
    return Path.cwd()


def build_context(index_content: str) -> str:
    base_header = "## Wiki — Project Knowledge Base"
    if len(index_content) <= MAX_CHARS:
        return f"{base_header}\n{index_content}"

    overflow = len(index_content) - MAX_CHARS
    warning = (
        "> ⚠️  **Wiki index has overflowed the injection budget.**\n"
        f"> Index size: {len(index_content)} chars · limit: {MAX_CHARS} · "
        f"overflow: {overflow} chars.\n"
        "> The text below is a *head slice* of `knowledge/index.md`. Sections "
        "beyond the cut were dropped from the system prompt and the LLM cannot "
        "see them until you read the file directly.\n"
        "> Fix: shorten section descriptions, move detail into "
        "`knowledge/concepts/`, or raise `CWM_MAX_INDEX_CHARS`. The full file "
        "is at `knowledge/index.md`.\n"
    )
    head = index_content[:MAX_CHARS]
    return f"{base_header}\n\n{warning}\n---\n\n{head}\n\n... (truncated — see warning above)"


def main():
    try:
        raw = sys.stdin.read()
        hook_input = json.loads(raw) if raw.strip() else {}
    except (json.JSONDecodeError, OSError):
        hook_input = {}

    project_root = resolve_project_root(hook_input)
    index_file = Path(
        os.environ.get("CWM_INDEX_FILE", project_root / "knowledge" / "index.md")
    )

    if not index_file.exists():
        sys.exit(0)

    try:
        index_content = index_file.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        sys.exit(0)

    if not index_content.strip():
        sys.exit(0)

    context = build_context(index_content)
    output = {
        "hookSpecificOutput": {
            "hookEventName": "SessionStart",
            "additionalContext": context,
        }
    }
    print(json.dumps(output, ensure_ascii=False))


if __name__ == "__main__":
    main()
