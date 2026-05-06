#!/usr/bin/env python3
"""
claude-wiki-memory — Query.

Ask the wiki a question from the terminal. Index-guided retrieval — no
vector DB, no embeddings. The full wiki is passed as LLM context and the
model decides what to cite.

Usage:
  python query.py "How does billing work?"
  python query.py "What did we decide about mobile?" --file-back
"""
import argparse
import asyncio
import os
import sys
from pathlib import Path

os.environ["CWM_INVOKED_BY"] = "memory_query"
os.environ["CLAUDE_INVOKED_BY"] = "memory_query"

sys.path.insert(0, str(Path(__file__).parent))
from config import KNOWLEDGE_DIR, MAX_QUERY_TURNS, LANGUAGE
from utils import read_all_wiki_content, today_str


QUERY_PROMPT_EN = """You are the knowledge base for this software project.
Answer the question using the wiki. Cite sources via [[wikilinks]].

QUESTION: {question}

WIKI:
{wiki_content}

{file_back_instruction}

Be concise. If the wiki has no answer, say so honestly.
"""

QUERY_PROMPT_RU = """Ты — база знаний этого программного проекта.
Ответь на вопрос, используя wiki. Цитируй источники через [[wikilinks]].

ВОПРОС: {question}

WIKI:
{wiki_content}

{file_back_instruction}

Будь краток. Если в wiki нет ответа — честно скажи об этом.
"""


async def run_query(question: str, file_back: bool):
    try:
        from claude_agent_sdk import query, ClaudeAgentOptions
    except ImportError:
        print("claude-agent-sdk is not installed.", file=sys.stderr)
        sys.exit(1)

    wiki_content = read_all_wiki_content()
    if not wiki_content.strip():
        print("Wiki is empty. Run a compilation first (or write index.md by hand).")
        return

    tools = ["Read", "Glob", "Grep"]
    file_back_instruction = ""
    if file_back:
        tools.extend(["Write", "Edit"])
        file_back_instruction = (
            "After answering:\n"
            "1. Save the answer in `qa/` with frontmatter "
            f"(`title`, `question`, `consulted`, `filed: {today_str()}`).\n"
            "2. Add the new Q&A entry to `index.md`.\n"
            "3. Append a one-line entry to `log.md`.\n"
        )

    template = QUERY_PROMPT_RU if LANGUAGE.startswith("ru") else QUERY_PROMPT_EN
    prompt = template.format(
        question=question,
        wiki_content=wiki_content,
        file_back_instruction=file_back_instruction,
    )

    try:
        async for event in query(
            prompt=prompt,
            options=ClaudeAgentOptions(
                allowed_tools=tools,
                max_turns=MAX_QUERY_TURNS,
                permission_mode="acceptEdits",
                cwd=str(KNOWLEDGE_DIR),
            ),
        ):
            if hasattr(event, "content"):
                for block in event.content:
                    if hasattr(block, "text"):
                        print(block.text, end="")
        print()
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description="Query the wiki knowledge base")
    parser.add_argument("question", help="Question to ask")
    parser.add_argument("--file-back", action="store_true",
                        help="Save the answer as a Q&A article in the wiki")
    args = parser.parse_args()
    asyncio.run(run_query(args.question, args.file_back))


if __name__ == "__main__":
    main()
