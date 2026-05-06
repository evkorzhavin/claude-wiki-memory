"""
claude-wiki-memory — Shared utilities.
"""
import hashlib
import json
import re
from datetime import datetime, timedelta
from pathlib import Path

from config import (
    DAILY_DIR, INDEX_FILE, CONCEPTS_DIR, CONNECTIONS_DIR, QA_DIR,
    STATE_FILE, LAST_FLUSH_FILE,
)


def today_str() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def now_iso() -> str:
    return datetime.now().isoformat()


def file_hash(path: Path) -> str:
    if not path.exists():
        return ""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# --- State management (atomic-ish) ---

def _load_json(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


def _save_json(path: Path, data: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def load_state() -> dict:
    return _load_json(STATE_FILE)


def save_state(state: dict):
    _save_json(STATE_FILE, state)


def load_last_flush() -> dict:
    return _load_json(LAST_FLUSH_FILE)


def save_last_flush(data: dict):
    _save_json(LAST_FLUSH_FILE, data)


# --- Wiki helpers ---

WIKILINK_RE = re.compile(r'\[\[([^\]]+)\]\]')


def extract_wikilinks(text: str) -> list[str]:
    """Return clean targets from `[[link]]` and `[[link|display]]` syntax."""
    raw = WIKILINK_RE.findall(text)
    out = []
    for link in raw:
        if "|" in link:
            link = link.split("|", 1)[0]
        link = link.strip()
        if link and "/" not in link and ".." not in link:
            out.append(link)
    return out


def wiki_article_exists(link: str) -> bool:
    for directory in (CONCEPTS_DIR, CONNECTIONS_DIR, QA_DIR):
        if (directory / f"{link}.md").exists():
            return True
    return False


def read_all_wiki_content() -> str:
    """Concatenate the entire wiki into a single string (for LLM context)."""
    parts = []
    if INDEX_FILE.exists():
        parts.append(f"# INDEX\n{INDEX_FILE.read_text(encoding='utf-8')}\n")
    for directory, label in (
        (CONCEPTS_DIR, "CONCEPT"),
        (CONNECTIONS_DIR, "CONNECTION"),
        (QA_DIR, "QA"),
    ):
        for f in sorted(directory.glob("*.md")):
            parts.append(f"# {label}: {f.stem}\n{f.read_text(encoding='utf-8')}\n")
    return "\n---\n".join(parts)


def get_daily_log_path(date_str: str | None = None) -> Path:
    if date_str is None:
        date_str = today_str()
    return DAILY_DIR / f"{date_str}.md"


def get_recent_daily_log(max_lines: int = 30) -> str:
    today = get_daily_log_path()
    if today.exists():
        return "\n".join(today.read_text(encoding="utf-8").splitlines()[-max_lines:])

    yesterday = datetime.now() - timedelta(days=1)
    y_path = get_daily_log_path(yesterday.strftime("%Y-%m-%d"))
    if y_path.exists():
        return "\n".join(y_path.read_text(encoding="utf-8").splitlines()[-max_lines:])
    return ""


def count_inbound_links(target: str) -> int:
    pattern = f"[[{target}]]"
    count = 0
    for directory in (CONCEPTS_DIR, CONNECTIONS_DIR, QA_DIR):
        for f in directory.glob("*.md"):
            if pattern in f.read_text(encoding="utf-8"):
                count += 1
    return count


def get_article_word_count(path: Path) -> int:
    text = path.read_text(encoding="utf-8")
    if text.startswith("---"):
        end = text.find("---", 3)
        if end != -1:
            text = text[end + 3:]
    return len(text.split())
