# Wiki — {{PROJECT_NAME}}

> Auto-loaded into every Claude Code session. Edit freely; the structure is what matters.

This is the entry point of the project's knowledge base. Every section below is one
or two sentences with a `[[wikilink]]` to a full article in `concepts/`. Keep it short —
this whole file gets injected into the LLM's context on every session start (8000-char limit).

## Project

A one-paragraph summary of what this project is. What stack, what server, how big.
Replace this with your own.

---

## Concepts

Add bullets here as you grow. Each `[[link]]` should resolve to a file in `concepts/`.

- [[architecture]] — Stack, layout, module boundaries
- [[deployment]] — How code reaches production
- [[testing]] — Test strategy, coverage, CI

## Connections

Articles in `connections/` capture non-obvious cross-cutting links between concepts.

## Deep resources

- `README.md` — public-facing project description
- `CLAUDE.md` — agent behaviour rules (if you have one)
- `docs/` or `Doc/` — long-form runbooks

## Last update

YYYY-MM-DD: Initial scaffold from claude-wiki-memory.
