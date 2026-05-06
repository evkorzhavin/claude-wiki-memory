# vs claude-mem and agentmemory

An honest comparison of the three persistent-memory systems for Claude Code I'm aware
of as of 2026. I built one of them; the other two are projects I respect. Each made
different bets, and the right tool depends on what you're trying to do.

The other two:

- [`claude-mem`](https://github.com/thedotmack/claude-mem) — automatic capture of
  every Claude Code action, compressed into observations, stored in SQLite + Chroma,
  served by a worker on `:37777`.
- [`agentmemory`](https://github.com/rohitg00/agentmemory) — automatic capture via 12
  hooks, multi-tier (working / episodic / semantic / procedural) memory, in-memory
  vector index + BM25 + knowledge graph, 107 REST + 51 MCP tools.

## Side-by-side

|  | `claude-mem` | `agentmemory` | `claude-wiki-memory` |
|---|---|---|---|
| **Capture** | auto, every PostToolUse | auto, 12 hook points | session boundaries (end / pre-compact) + manual |
| **Storage** | SQLite + Chroma vector DB | iii-engine + in-memory vector index | Markdown files in your repo |
| **Retrieval** | semantic search via embeddings | BM25 + vectors + KG, RRF | grep + LLM context window |
| **Auto-injection** | top-N results into session | top-N results into session | full `index.md` (≤ 8000 chars) verbatim |
| **Background services** | worker on `:37777` | services on `:3111` and `:3113` | none |
| **Dependencies** | Bun + Python `uv` + Chroma | iii-engine + embedding model | `python3` + (optional) `claude-agent-sdk` |
| **Codebase size** | ~? LOC, multi-language | ~21k LOC, 800 tests | ~1.3k LOC, 0 tests (yet) |
| **License** | AGPL-3.0 | unspecified at time of writing | MIT |
| **Status** | beta | v0.9.4 | v0.x — extracted from production use |
| **Privacy posture** | local first | local first | local first |
| **In-git artefacts** | no | no | **yes** (the wiki is the artefact) |
| **Per-machine artefacts** | yes | yes | yes (auto-memory only) |

---

## What each is best at

### `claude-mem` shines when…

…you want maximum automation and you trust an LLM to filter for you. You don't want to
think about what to save; you want to ask "what did I decide about X?" and get an
answer. The Chroma-backed search is real semantic search — it'll find a session that
mentioned "auth" when you ask about "login flow."

The cost is a worker on a port and a sizable dependency tree (Bun + uv + Python +
Chroma). For a single dev box this is fine; for shared / locked-down environments it's
friction.

### `agentmemory` shines when…

…you want what `claude-mem` offers but with no external services, more retrieval
sophistication (the BM25 + vector + KG combo with RRF is genuinely good), and a
production-grade test suite. The four-tier memory model
(working / episodic / semantic / procedural) is the most thoughtful classification I've
seen in the space.

The cost is complexity. 21k LOC, 107 endpoints, 51 MCP tools — there's a lot of
surface and a lot you'd need to learn before you could confidently customize it. The
auto-capture model also means it's harder to know what's in your memory at any moment.

### `claude-wiki-memory` shines when…

…you want what's in memory to be **legible**. You want to read the wiki yourself, send
it through code review, diff it, hand it to a teammate. You want guarantees about what
will be in the LLM's context (not "the embeddings think this is relevant"). You want
to bring zero new infrastructure into your project.

The cost is discipline. Auto-capture only fires on session boundaries — you don't get
"every command logged," and the LLM filter sometimes drops things you wish it had kept.
The retrieval is whatever the LLM does with `index.md` plus its `Read` tool, which
means you have to write `index.md` well.

---

## When you should *not* use this system

Be honest about the trade. This system is wrong for you if:

1. **You have hundreds of sessions a week and want them all searchable.** Use
   `agentmemory`. The auto-capture model is what you want.

2. **You want to ask vague semantic questions like "what did we discuss in October?".**
   Use either of the other two. This system has no embeddings.

3. **You don't want to maintain a wiki, even a sparse one.** Either of the other two
   require less ongoing curation. The whole point of this system is that *you* (or
   your team) own the wiki.

4. **You need cross-session retrieval to be ranked by relevance.** This system shows
   the LLM the entire wiki and lets the LLM decide. Other systems rank with retrieval
   models. For very large knowledge bases, ranking helps. For ~50 articles, it
   doesn't.

5. **You're an individual contributor on someone else's repo and can't add a
   `knowledge/` directory.** This system needs the `knowledge/` to live in the repo
   to be valuable. (You could keep a personal copy outside the repo, but at that
   point it's just `agentmemory` with extra steps.)

---

## When you should use this system

You should reach for `claude-wiki-memory` if:

1. **You want what's in memory to live in git.** Code review, blame, diffs, the whole
   thing. Your team should agree on the wiki the same way they agree on the code.

2. **You distrust auto-capture.** Either because of secrets / PII concerns, or because
   you've watched auto-capture systems accumulate noise and seen retrieval get worse
   over time. This system makes the LLM filter explicit and easy to tune.

3. **You want zero background services.** Nothing on a port, nothing keeping itself
   alive, nothing to monitor.

4. **Your memory is small and shape-known.** Twenty to a hundred concepts is the sweet
   spot. The whole wiki fits in a single LLM context. Retrieval becomes "which file
   should I read?" rather than "which embedding cluster is closest?"

5. **You speak Russian (or any non-English language) and want LLM prompts in your
   language.** This system has language switches in flush / compile / query / lint.
   Embedding-based systems are weaker on non-English text.

6. **You've already got `CLAUDE.md`, `FIXES.md`, runbooks in `Doc/`, and an
   `index.md` would slot naturally next to them.** The system was built around this
   shape. If your project already looks like this, install is one command and the
   wiki feels like the natural extension.

---

## The deepest difference

The three systems have different theories of memory:

- `claude-mem`'s theory: **memory is everything, ranked.** Capture all, retrieve top-K.
- `agentmemory`'s theory: **memory is structured, with tiers.** Different kinds of
  facts have different lifetimes and retrieval patterns; honour that.
- `claude-wiki-memory`'s theory: **memory is a written artefact.** A team's
  understanding of a project crystallizes into pages someone wrote on purpose. The
  agent's job is to maintain those pages and load them into context.

Each theory is right for some kinds of work. Mine is best when the goal is shared
team understanding of a long-lived project. The other two are best when the goal is
making a single human's flow with the agent more efficient.

If you're not sure which fits, the cheapest experiment: try this system first. It
takes one command to install and one command to remove. If you find yourself wishing
for fuzzy retrieval across thousands of sessions, you'll know — and then `agentmemory`
will feel obviously right.
