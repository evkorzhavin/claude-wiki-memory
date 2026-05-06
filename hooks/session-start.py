#!/usr/bin/env python3
"""
claude-wiki-memory — SessionStart hook.

Reads the project's wiki index and injects it into Claude Code's session
context as additionalContext. Pure I/O, no API calls, runs in <1 sec.

Resolves the project root in the following order:
  1. CWM_PROJECT_ROOT environment variable (set by Claude Code's `cwd`)
  2. The cwd field from hook stdin payload
  3. Current working directory

The wiki index lives at <project_root>/knowledge/index.md by default,
overridable via CWM_INDEX_FILE.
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

    context = f"## Wiki — Project Knowledge Base\n{index_content}"
    if len(context) > MAX_CHARS:
        context = context[:MAX_CHARS] + "\n\n... (truncated)"

    output = {
        "hookSpecificOutput": {
            "hookEventName": "SessionStart",
            "additionalContext": context,
        }
    }
    print(json.dumps(output, ensure_ascii=False))


if __name__ == "__main__":
    main()
