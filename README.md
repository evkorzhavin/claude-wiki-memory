# claude-wiki-memory

> Persistent, two-layer memory for [Claude Code](https://claude.ai/code) — a curated wiki in your repo plus structured auto-memory in your harness. No vector DB. No background services. No telemetry.

```bash
curl -sSL https://raw.githubusercontent.com/evkorzhavin/memory/main/install.sh | bash
```

That's it. Open Claude Code in any project, the wiki loads at session start, the
hooks capture worthwhile facts at session end, and the slash commands let you write
to memory by hand whenever the moment is right.

---

## Why another memory tool?

Compared with [`claude-mem`](https://github.com/thedotmack/claude-mem) and
[`agentmemory`](https://github.com/rohitg00/agentmemory), this project deliberately
ships **less infrastructure and more discipline**.

| | `claude-mem` | `agentmemory` | **claude-wiki-memory** |
|---|---|---|---|
| Storage | SQLite + Chroma vector DB | iii-engine + in-memory vector index | Markdown files in your repo |
| Search | semantic embeddings | BM25 + vectors + knowledge graph | grep + LLM context window |
| Capture | auto, every PostToolUse | auto, 12 hooks | flush at session end / compact + manual |
| Background services | worker on `:37777` | services on `:3111` and `:3113` | none |
| Dependencies | Bun + Python `uv` + Chroma | iii-engine + embedding model | `python3` + (optional) `claude-agent-sdk` |
| Loading guarantee | retrieval ≈ heuristic | retrieval ≈ heuristic | 100% — index is injected verbatim |
| Best for | "remember everything" | "remember everything, locally" | "remember the right things, on purpose" |

If you trust an LLM to filter for you, the others are great. If you want a curated
knowledge base that *also* captures unstructured turns when they're worth it — this is for you.

See `docs/vs-claude-mem-and-agentmemory.md` for the long version.

---

## What it actually does

Two layers, side by side:

```
┌────────────────────────────────────────────┬───────────────────────────────────────────┐
│         LAYER 1 — WIKI                     │      LAYER 2 — AUTO-MEMORY                │
│         (lives in your repo)               │      (lives in ~/.claude/projects/<id>/)  │
├────────────────────────────────────────────┼───────────────────────────────────────────┤
│ knowledge/                                 │ memory/                                   │
│ ├── index.md              ← entry point    │ ├── MEMORY.md           ← entry point     │
│ ├── concepts/                              │ ├── feedback_*.md                         │
│ │   ├── architecture.md                    │ ├── project_*.md                          │
│ │   ├── billing.md                         │ ├── user_*.md                             │
│ │   └── …                                  │ └── reference_*.md                        │
│ ├── connections/                           │                                           │
│ ├── daily/               ← raw transcripts │                                           │
│ └── log.md                                 │                                           │
│                                            │                                           │
│ Loaded by:  SessionStart hook → index.md   │ Loaded by:  Claude Code harness → MEMORY  │
│ Updated by: SessionEnd / PreCompact hooks  │ Updated by: /learn (and you, by hand)     │
│             + manual edits                 │                                           │
│ Stores:     architecture, patterns, fixes  │ Stores:     preferences, rules, status    │
│ In git:     yes                            │ In git:     no (per-machine)              │
└────────────────────────────────────────────┴───────────────────────────────────────────┘
```

Both load on every session start. They are not redundant — they have different
audiences (the team / the agent) and different lifetimes (the project / your relationship
with the agent). Full architecture writeup in [`ARCHITECTURE.md`](ARCHITECTURE.md).

---

## Pipeline

```
Claude Code session
    │
    ├─ SessionStart hook ──► reads knowledge/index.md, injects as additionalContext
    │
    ├─ [you work]
    │
    └─ SessionEnd hook  ──► reads transcript.jsonl, writes /tmp/cwm_flush_*
                            spawns flush.py in background (detached)
                                │
                                ├─ calls Claude via claude-agent-sdk
                                ├─ extracts key facts (or "FLUSH_OK" → discard)
                                ├─ appends to knowledge/daily/<date>.md
                                └─ if past 22:00, spawns compile.py
                                        │
                                        └─ rewrites knowledge/concepts/*.md from daily logs
```

Plus, separately:

- **`/learn`** — capture one focused lesson from the current session into the right place.
- **`/remember <query>`** — search both layers for a topic.
- **`compile.py --all`** — recompile every daily log into the wiki.
- **`query.py "How does X work?"`** — ask the wiki a question from the terminal.
- **`lint.py`** — seven health checks (broken links, orphans, stale articles, contradictions).

---

## Install

```bash
curl -sSL https://raw.githubusercontent.com/evkorzhavin/memory/main/install.sh | bash
```

The installer:
1. Drops three hooks into `~/.claude/hooks/` (prefixed `cwm-`).
2. Drops six scripts into `~/.claude/memory-scripts/`.
3. Drops two slash commands into `~/.claude/commands/`.
4. In the **current directory** scaffolds `knowledge/`, `daily/`, and `.claude/settings.json` —
   only files that don't already exist.
5. Merges hook entries into an existing `settings.json` if you have one.

Idempotent. Re-run to upgrade hook/script files in place. Never overwrites your content.

For a manual install (or to vet before piping `curl | bash`), see [`INSTALL.md`](INSTALL.md).

---

## Configuration

Everything is environment-variable driven. Sensible defaults; nothing required.

| Variable | Default | Effect |
|---|---|---|
| `CWM_PROJECT_ROOT` | `$cwd` | Project root (everything else hangs off this) |
| `CWM_KNOWLEDGE_DIR` | `$root/knowledge` | Where the wiki lives |
| `CWM_DAILY_DIR` | `$root/daily` | Where raw daily logs go |
| `CWM_SCRIPTS_DIR` | `~/.claude/memory-scripts` | Where the engine lives |
| `CWM_MAX_INDEX_CHARS` | `8000` | Max chars injected on session start |
| `CWM_MAX_TURNS` | `30` | Max conversation turns captured per flush |
| `CWM_MAX_TRANSCRIPT_CHARS` | `15000` | Max chars per flush |
| `CWM_FLUSH_DEDUP_SECONDS` | `60` | Skip flushes from same session within window |
| `CWM_COMPILE_AFTER_HOUR` | `22` | When automatic compile is allowed to fire |
| `CWM_MIN_TURNS_SESSION_END` | `1` | Threshold for SessionEnd flush |
| `CWM_MIN_TURNS_PRE_COMPACT` | `5` | Threshold for PreCompact flush |
| `CWM_MAX_FLUSH_TURNS` | `2` | LLM turn budget for flush |
| `CWM_MAX_COMPILE_TURNS` | `30` | LLM turn budget for compile |
| `CWM_MAX_QUERY_TURNS` | `15` | LLM turn budget for query |
| `CWM_LANGUAGE` | `en` | LLM prompt language; `ru` for Russian |

---

## Documentation

- [`ARCHITECTURE.md`](ARCHITECTURE.md) — how the two layers work, what each file does, and why
- [`INSTALL.md`](INSTALL.md) — manual / advanced install paths
- [`docs/how-it-works.md`](docs/how-it-works.md) — pipeline walkthrough with diagrams
- [`docs/memory-types.md`](docs/memory-types.md) — `feedback` / `project` / `user` / `reference` cheat sheet
- [`docs/writing-good-memories.md`](docs/writing-good-memories.md) — what to save, what to skip
- [`docs/troubleshooting.md`](docs/troubleshooting.md) — common breakage and fixes
- [`docs/vs-claude-mem-and-agentmemory.md`](docs/vs-claude-mem-and-agentmemory.md) — honest comparison

## Status

This is the cleaned-up, generalized version of a memory system that has been running on a
real Russian-language SaaS for several months. The patterns it encodes were paid for in
real bugs.

It is intentionally not a framework. It is a small pile of Python plus three Claude Code
hooks, all readable in one sitting. Bring your own discipline; the tool stays out of the way.

## License

MIT. See [`LICENSE`](LICENSE).
