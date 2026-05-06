#!/usr/bin/env python3
"""
claude-wiki-memory — Lint.

Seven health checks for wiki integrity. Checks 1-6 are structural (no API
calls, free). Check 7 uses the LLM to flag contradictions.

Usage:
  python lint.py                    # all checks
  python lint.py --structural-only  # skip the LLM contradiction check
"""
import argparse
import asyncio
import os
import sys
from pathlib import Path

os.environ["CWM_INVOKED_BY"] = "memory_lint"
os.environ["CLAUDE_INVOKED_BY"] = "memory_lint"

sys.path.insert(0, str(Path(__file__).parent))
from config import (
    CONCEPTS_DIR, CONNECTIONS_DIR, QA_DIR, INDEX_FILE, DAILY_DIR,
    REPORTS_DIR, PROJECT_ROOT, LANGUAGE,
)
from utils import (
    today_str, extract_wikilinks, wiki_article_exists,
    get_article_word_count, read_all_wiki_content, load_state, file_hash,
)


def check_broken_links() -> list[str]:
    issues = []
    for directory in (CONCEPTS_DIR, CONNECTIONS_DIR, QA_DIR):
        for f in directory.glob("*.md"):
            for link in extract_wikilinks(f.read_text(encoding="utf-8")):
                if not wiki_article_exists(link):
                    issues.append(f"Broken link: [[{link}]] in {f.relative_to(PROJECT_ROOT)}")
    if INDEX_FILE.exists():
        for link in extract_wikilinks(INDEX_FILE.read_text(encoding="utf-8")):
            if not wiki_article_exists(link):
                issues.append(f"Broken link in index.md: [[{link}]]")
    return issues


def check_orphan_pages() -> list[str]:
    index_content = INDEX_FILE.read_text(encoding="utf-8") if INDEX_FILE.exists() else ""
    all_articles: dict[str, Path] = {}
    inbound: dict[str, set[str]] = {}

    for directory in (CONCEPTS_DIR, CONNECTIONS_DIR, QA_DIR):
        for f in directory.glob("*.md"):
            all_articles[f.stem] = f
            for link in extract_wikilinks(f.read_text(encoding="utf-8")):
                if link != f.stem:
                    inbound.setdefault(link, set()).add(f.stem)

    for link in extract_wikilinks(index_content):
        inbound.setdefault(link, set()).add("__index__")

    return [
        f"Orphan (0 inbound): {p.relative_to(PROJECT_ROOT)}"
        for name, p in all_articles.items()
        if not inbound.get(name)
    ]


def check_orphan_sources() -> list[str]:
    state = load_state()
    compiled = state.get("compiled_hashes", {})
    return [
        f"Uncompiled log: {p.name}"
        for p in sorted(DAILY_DIR.glob("*.md"))
        if p.stem not in compiled
    ]


def check_stale_articles() -> list[str]:
    state = load_state()
    compiled = state.get("compiled_hashes", {})
    issues = []
    for date_str, old_hash in compiled.items():
        log_path = DAILY_DIR / f"{date_str}.md"
        if log_path.exists() and file_hash(log_path) != old_hash:
            issues.append(f"Stale compilation: {date_str} (log changed)")
    return issues


def check_missing_backlinks() -> list[str]:
    articles: dict[str, list[str]] = {}
    for directory in (CONCEPTS_DIR, CONNECTIONS_DIR, QA_DIR):
        for f in directory.glob("*.md"):
            articles[f.stem] = extract_wikilinks(f.read_text(encoding="utf-8"))
    issues = []
    for name, links in articles.items():
        for target in links:
            if target in articles and target != name:
                if name not in articles[target]:
                    issues.append(f"Missing backlink: {name} → {target}")
    return issues


def check_sparse_articles() -> list[str]:
    issues = []
    for directory in (CONCEPTS_DIR, CONNECTIONS_DIR, QA_DIR):
        for f in directory.glob("*.md"):
            wc = get_article_word_count(f)
            if wc < 200:
                issues.append(f"Sparse ({wc} words): {f.relative_to(PROJECT_ROOT)}")
    return issues


CONTRADICT_PROMPT_EN = """Analyze this project's knowledge base for CONTRADICTIONS.

Look for:
1. Facts that contradict each other across different articles
2. Outdated statements
3. Inconsistent numbers, dates, names

If there are no contradictions, reply: NO_CONTRADICTIONS

Otherwise, list them as:
- CONTRADICTION: [description]. Article A says X, article B says Y.

KNOWLEDGE BASE:
{wiki_content}
"""

CONTRADICT_PROMPT_RU = """Проанализируй базу знаний проекта на предмет ПРОТИВОРЕЧИЙ.

Ищи:
1. Факты, противоречащие друг другу в разных статьях
2. Устаревшие утверждения
3. Несогласованные числа, даты, названия

Если противоречий нет — верни: NO_CONTRADICTIONS

Если есть — верни список в формате:
- ПРОТИВОРЕЧИЕ: [описание]. Статья A говорит X, статья B говорит Y.

БАЗА ЗНАНИЙ:
{wiki_content}
"""


async def check_contradictions() -> list[str]:
    try:
        from claude_agent_sdk import query, ClaudeAgentOptions
    except ImportError:
        return ["LLM check skipped: claude-agent-sdk not installed"]

    wiki_content = read_all_wiki_content()
    if not wiki_content.strip():
        return []

    template = CONTRADICT_PROMPT_RU if LANGUAGE.startswith("ru") else CONTRADICT_PROMPT_EN
    prompt = template.format(wiki_content=wiki_content[:12000])

    try:
        parts = []
        async for event in query(
            prompt=prompt,
            options=ClaudeAgentOptions(allowed_tools=[], max_turns=2),
        ):
            if hasattr(event, "content"):
                for block in event.content:
                    if hasattr(block, "text"):
                        parts.append(block.text)
        result = "".join(parts).strip()
        if not result or "NO_CONTRADICTIONS" in result.upper():
            return []
        return [line[2:].strip() for line in result.splitlines() if line.strip().startswith("- ")]
    except Exception as e:
        return [f"LLM check error: {e}"]


def main():
    parser = argparse.ArgumentParser(description="Wiki health check")
    parser.add_argument("--structural-only", action="store_true",
                        help="Skip the LLM-based contradiction check")
    args = parser.parse_args()

    print(f"Wiki lint — {today_str()}\n")
    all_issues: dict[str, list[str]] = {}

    checks = [
        ("1. Broken links", check_broken_links),
        ("2. Orphan pages", check_orphan_pages),
        ("3. Uncompiled logs", check_orphan_sources),
        ("4. Stale articles", check_stale_articles),
        ("5. Missing backlinks", check_missing_backlinks),
        ("6. Sparse articles (<200 words)", check_sparse_articles),
    ]

    for name, fn in checks:
        print(f"  {name}...", end=" ", flush=True)
        issues = fn()
        all_issues[name] = issues
        print("OK" if not issues else f"{len(issues)} problem(s)")

    if not args.structural_only:
        name = "7. Contradictions (LLM)"
        print(f"  {name}...", end=" ", flush=True)
        issues = asyncio.run(check_contradictions())
        all_issues[name] = issues
        print("OK" if not issues else f"{len(issues)} problem(s)")

    total = sum(len(v) for v in all_issues.values())
    lines = [f"# Lint Report — {today_str()}", f"\nTotal problems: **{total}**\n"]
    for name, issues in all_issues.items():
        lines.append(f"## {name}")
        if issues:
            lines.extend(f"- {i}" for i in issues)
        else:
            lines.append("OK")
        lines.append("")

    report = "\n".join(lines)
    print(f"\n{report}")

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    out = REPORTS_DIR / f"lint-{today_str()}.md"
    out.write_text(report, encoding="utf-8")
    print(f"\nReport saved: {out.relative_to(PROJECT_ROOT) if str(out).startswith(str(PROJECT_ROOT)) else out}")


if __name__ == "__main__":
    main()
