#!/usr/bin/env python3
"""
claude-wiki-memory — SessionEnd hook.

Captures the conversation transcript when a Claude Code session closes,
writes it to a tempfile, and spawns flush.py as a detached background
process to extract key facts via the Claude Agent SDK.

Recursion guard: bails if invoked while flush/compile is already running
(detected via CWM_INVOKED_BY env var).
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

# Recursion guard
if os.environ.get("CWM_INVOKED_BY") or os.environ.get("CLAUDE_INVOKED_BY"):
    sys.exit(0)

MAX_TURNS = int(os.environ.get("CWM_MAX_TURNS", "30"))
MAX_CHARS = int(os.environ.get("CWM_MAX_TRANSCRIPT_CHARS", "15000"))
MIN_TURNS = int(os.environ.get("CWM_MIN_TURNS_SESSION_END", "1"))


def resolve_project_root(hook_input: dict) -> Path:
    env_root = os.environ.get("CWM_PROJECT_ROOT")
    if env_root:
        return Path(env_root)
    cwd = hook_input.get("cwd")
    if cwd:
        return Path(cwd)
    return Path.cwd()


def extract_turns(transcript_path: str) -> list[dict]:
    turns: list[dict] = []
    path = Path(transcript_path)
    if not path.exists():
        return turns

    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue

            role = entry.get("role", "")
            content = entry.get("content", "")
            if isinstance(content, list):
                parts = []
                for block in content:
                    if isinstance(block, dict) and block.get("type") == "text":
                        parts.append(block.get("text", ""))
                    elif isinstance(block, str):
                        parts.append(block)
                content = "\n".join(parts)

            if role and content:
                turns.append({"role": role, "content": content})
    except (OSError, UnicodeDecodeError):
        return turns

    return turns[-MAX_TURNS:]


def main():
    try:
        raw = sys.stdin.read()
        hook_input = json.loads(raw) if raw.strip() else {}
    except (json.JSONDecodeError, OSError):
        hook_input = {}

    session_id = hook_input.get("session_id", "unknown")
    transcript_path = hook_input.get("transcript_path", "")
    if not transcript_path:
        sys.exit(0)

    turns = extract_turns(transcript_path)
    if len(turns) < MIN_TURNS:
        sys.exit(0)

    parts = []
    total = 0
    for turn in reversed(turns):
        text = f"**{turn['role']}**: {turn['content']}\n"
        if total + len(text) > MAX_CHARS:
            break
        parts.insert(0, text)
        total += len(text)
    if not parts:
        sys.exit(0)
    context = "\n".join(parts)

    project_root = resolve_project_root(hook_input)
    scripts_dir = Path(
        os.environ.get("CWM_SCRIPTS_DIR", str(Path.home() / ".claude" / "memory-scripts"))
    )
    flush_script = scripts_dir / "flush.py"
    if not flush_script.exists():
        sys.exit(0)

    tmp = tempfile.NamedTemporaryFile(
        mode="w", suffix=".md", prefix="cwm_flush_",
        dir=tempfile.gettempdir(), delete=False, encoding="utf-8",
    )
    tmp.write(f"# Session: {session_id}\n# Source: session-end\n# Project: {project_root}\n\n")
    tmp.write(context)
    tmp.close()

    env = os.environ.copy()
    env["CWM_INVOKED_BY"] = "memory_flush"
    env["CWM_PROJECT_ROOT"] = str(project_root)

    subprocess.Popen(
        [sys.executable, str(flush_script), tmp.name, session_id],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )


if __name__ == "__main__":
    main()
