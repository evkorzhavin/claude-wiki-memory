"""
claude-wiki-memory — Configuration.

All paths are derived from CWM_PROJECT_ROOT. Override any of the env vars
below to customize. Defaults match the suggested layout in the README.
"""
import os
from pathlib import Path


def _path_from_env(key: str, default: Path) -> Path:
    return Path(os.environ.get(key, str(default)))


# Project root — every other path hangs off this
PROJECT_ROOT = Path(os.environ.get("CWM_PROJECT_ROOT", os.getcwd()))

# Wiki content (LLM-owned)
KNOWLEDGE_DIR = _path_from_env("CWM_KNOWLEDGE_DIR", PROJECT_ROOT / "knowledge")
CONCEPTS_DIR = KNOWLEDGE_DIR / "concepts"
CONNECTIONS_DIR = KNOWLEDGE_DIR / "connections"
QA_DIR = KNOWLEDGE_DIR / "qa"
INDEX_FILE = KNOWLEDGE_DIR / "index.md"
LOG_FILE = KNOWLEDGE_DIR / "log.md"

# Daily logs (raw transcripts → compiled into wiki)
DAILY_DIR = _path_from_env("CWM_DAILY_DIR", PROJECT_ROOT / "daily")

# State (hashes, dedup, lock files) — kept inside scripts dir, not the project
SCRIPTS_DIR = Path(
    os.environ.get("CWM_SCRIPTS_DIR", str(Path.home() / ".claude" / "memory-scripts"))
)
STATE_DIR = _path_from_env("CWM_STATE_DIR", SCRIPTS_DIR / ".state")
STATE_FILE = STATE_DIR / "state.json"
LAST_FLUSH_FILE = STATE_DIR / "last-flush.json"

# Reports (lint output)
REPORTS_DIR = _path_from_env("CWM_REPORTS_DIR", PROJECT_ROOT / "reports")

# Optional project context (loaded by compile.py for better LLM grounding)
PROJECT_CONTEXT_FILES = [
    PROJECT_ROOT / "CLAUDE.md",
    PROJECT_ROOT / "README.md",
    PROJECT_ROOT / ".claude" / "CONTEXT.md",
]

# Hook / pipeline tunables
MAX_INDEX_CHARS = int(os.environ.get("CWM_MAX_INDEX_CHARS", "8000"))
MAX_TRANSCRIPT_TURNS = int(os.environ.get("CWM_MAX_TURNS", "30"))
MAX_TRANSCRIPT_CHARS = int(os.environ.get("CWM_MAX_TRANSCRIPT_CHARS", "15000"))
FLUSH_DEDUP_SECONDS = int(os.environ.get("CWM_FLUSH_DEDUP_SECONDS", "60"))
COMPILE_AFTER_HOUR = int(os.environ.get("CWM_COMPILE_AFTER_HOUR", "22"))
MIN_TURNS_SESSION_END = int(os.environ.get("CWM_MIN_TURNS_SESSION_END", "1"))
MIN_TURNS_PRE_COMPACT = int(os.environ.get("CWM_MIN_TURNS_PRE_COMPACT", "5"))

# Claude Agent SDK turn limits
MAX_FLUSH_TURNS = int(os.environ.get("CWM_MAX_FLUSH_TURNS", "2"))
MAX_COMPILE_TURNS = int(os.environ.get("CWM_MAX_COMPILE_TURNS", "30"))
MAX_QUERY_TURNS = int(os.environ.get("CWM_MAX_QUERY_TURNS", "15"))

# Language for LLM prompts ("en" or "ru" by default; any string works as label)
LANGUAGE = os.environ.get("CWM_LANGUAGE", "en")

# Ensure directories exist (idempotent)
for d in (DAILY_DIR, KNOWLEDGE_DIR, CONCEPTS_DIR, CONNECTIONS_DIR, QA_DIR,
          REPORTS_DIR, STATE_DIR):
    try:
        d.mkdir(parents=True, exist_ok=True)
    except OSError:
        # Read-only filesystems are fine — the relevant script will fail later
        pass
