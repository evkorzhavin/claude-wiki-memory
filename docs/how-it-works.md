# How it works

A walkthrough of what happens at every step of the memory pipeline. Read this if you
want to understand the system well enough to debug it when it misbehaves, or to lift
parts of it for your own design.

---

## The five things that ever happen

Anything in this system is one of:

1. **Session starts.** The `SessionStart` hook injects `knowledge/index.md` into the
   LLM's context.
2. **Session ends or compacts.** The `SessionEnd` (or `PreCompact`) hook captures the
   transcript and spawns a background `flush.py`.
3. **`flush.py` runs in the background.** Calls Claude, extracts key facts, appends
   them to today's daily log. Maybe schedules `compile.py`.
4. **`compile.py` runs (scheduled or manual).** Reads accumulated daily logs, rewrites
   `knowledge/concepts/*.md`.
5. **A human writes to memory directly.** Via `/learn`, by editing files in `memory/`,
   or by editing wiki articles by hand.

Everything else — `query.py`, `lint.py`, `/remember` — is a derivative of these.

---

## 1. Session start

```
You open Claude Code in <project>
    │
    ▼
Claude Code reads <project>/.claude/settings.json
    │
    ▼
Sees:  hooks.SessionStart[].hooks[].command
    │
    ▼
Runs:  python3 ~/.claude/hooks/cwm-session-start.py
    │   stdin = JSON like {"session_id": "...", "transcript_path": "...", "cwd": "..."}
    │
    ▼
The hook:
    1. Resolves project root (env var → cwd from stdin → os.getcwd())
    2. Reads <root>/knowledge/index.md
    3. Truncates to 8000 chars
    4. Writes JSON to stdout:
       {
         "hookSpecificOutput": {
           "hookEventName": "SessionStart",
           "additionalContext": "## Wiki — …\n…"
         }
       }
    │
    ▼
Claude Code prepends this to the system prompt for the new session.
```

The whole thing is pure I/O. No subprocess. No API call. Should run in well under
a second on any reasonable filesystem.

If `index.md` doesn't exist, the hook exits 0 silently. Sessions still work — they
just don't have the wiki preloaded.

### Why the index, not the whole wiki

You can fit ~25 article summaries into 8000 chars. You cannot fit 25 full articles —
even into 100k. The index is a *map* the agent uses to decide what to `Read` when a
question comes up. Trying to preload the whole wiki would crowd out everything else
in context.

---

## 2. Session ends (or context is about to be compacted)

```
Claude Code closes / about to /compact
    │
    ▼
Runs:  python3 ~/.claude/hooks/cwm-session-end.py     (or cwm-pre-compact.py)
    │   stdin = {"session_id": "...", "transcript_path": "/path/to/conversation.jsonl", ...}
    │
    ▼
The hook:
    1. Reads transcript JSONL — last 30 turns by default
    2. Builds a Markdown blob of last ~15k chars
    3. Writes to /tmp/cwm_flush_XXXXX.md
    4. Spawns:
         python3 ~/.claude/memory-scripts/flush.py /tmp/cwm_flush_XXXXX.md <session_id>
       with start_new_session=True (its own process group)
       and CWM_INVOKED_BY=memory_flush in the env (recursion guard)
    5. Exits — does NOT wait for flush.py
```

The hook's job is to **survive Claude Code closing**. By the time the hook returns,
flush.py is already detached and running. If you `Ctrl-C` Claude Code, flush.py keeps
going.

### Why two hooks for the same logic

`SessionEnd` fires when you close the conversation cleanly. But if Claude Code
auto-compacts your context (which discards the transcript before SessionEnd would
fire), you'd lose everything. `PreCompact` is the safety net — it fires *before*
compaction, captures what's there, and uses a higher turn threshold (5 vs 1) to avoid
flushing trivial short sessions.

---

## 3. flush.py runs in the background

```
flush.py <context_file> <session_id>
    │
    ▼
1. Dedup check: was this session_id flushed in the last 60 seconds?
   ├─ YES → delete tempfile, exit
   └─ NO  → continue
    │
    ▼
2. Read tempfile, delete it
    │
    ▼
3. Call Claude via claude-agent-sdk:
   prompt = "extract key facts from this conversation, or reply FLUSH_OK"
   max_turns = 2
   no tools
    │
    ▼
4. Got the result:
   ├─ "FLUSH_OK"  → record the dedup, exit (no append to daily log)
   └─ structured  → append to <project>/daily/<today>.md with file lock
    │
    ▼
5. Past 22:00 (configurable)?
   ├─ NO  → exit
   └─ YES → if today's daily log hash differs from last compile,
            spawn compile.py in background. Skip if a compile is already running
            (flock-based check).
```

### Why the dedup window

If you open and close a session quickly, or `/compact` fires immediately followed
by closing the session, you'd flush twice with overlapping turn ranges. The dedup
window keeps that from filling up your daily log with redundant material.

### Why `FLUSH_OK` matters

This is the system's **first noise filter**. The LLM is given clear instructions to
return one literal word if nothing in the conversation is worth remembering. Without
this, every session — including ones spent helping you write a one-line bash command —
adds an entry to the daily log, and your wiki accumulates trivia.

In practice the LLM returns `FLUSH_OK` for ~30-50% of short sessions. Hence the
emphasis on it being a *literal* word rather than a structured "no" — easier for the
LLM to comply with reliably.

### Why a separate daily file per day

Two reasons:

1. **Compile is incremental.** It only re-processes daily logs whose hash changed.
   Per-day granularity is the natural unit.
2. **Roll-back-ability.** If compile produces a bad article, you can `git diff` to
   see the source daily log and re-run compile manually with `--file`.

---

## 4. compile.py rewrites the wiki

```
compile.py [--all | --file <path> | --dry-run]
    │
    ▼
1. flock(.compile.lock) — bail if another compile is running
    │
    ▼
2. Decide what to compile:
   ├─ --all       → every daily log
   ├─ --file path → just that one
   └─ default     → daily logs whose hash differs from compiled_hashes in state.json
    │
    ▼
3. Snapshot all .ts/.tsx/.js/.json/.md/.py files in PROJECT_ROOT (security check)
    │
    ▼
4. For each daily log:
     a. Read existing wiki (full content of knowledge/)
     b. Read project context (CLAUDE.md, README.md, optional)
     c. Call Claude via SDK with permission_mode=acceptEdits, cwd=knowledge/
        max_turns = 30, allowed_tools = [Read, Write, Edit, Glob, Grep]
        Prompt: "extract 2-7 concepts, write them as articles, update the index"
     d. Re-snapshot file tree; if any file outside knowledge/ was created/modified,
        log a SECURITY entry to compile-errors.log (defence in depth)
     e. Update state.json: compiled_hashes[date_str] = file_hash(daily_log)
    │
    ▼
5. Release lock, exit
```

### Why permission_mode=acceptEdits

Compile is fully automated — it has to accept its own edits or it would deadlock
asking the user. The risk (the agent edits something it shouldn't) is mitigated by
running with `cwd=knowledge/` so relative paths stay scoped, plus the pre/post
file-tree snapshot.

### Why max 30 turns

Compile may need to read the existing wiki, write 5-7 new articles, edit 2-3 existing
ones, and update the index. That's a few dozen tool calls. 30 is a generous ceiling;
typical compiles finish in 10-15.

---

## 5. Manual writes

The pipeline is good but not infallible. The four manual paths exist for what it
misses:

- **`/learn`** — "this lesson is worth keeping; don't wait for SessionEnd to maybe
  catch it." The slash command tells Claude to pick the single most non-obvious thing
  from the recent turns and file it in the right place (wiki article, memory entry,
  or `learned-patterns.md`).

- **Editing `memory/*.md` by hand** — for things the agent shouldn't have seen at all.
  Credentials. Personal preferences. "I'm trying to wean myself off `console.log`."
  These never go through the LLM at all.

- **Editing `knowledge/concepts/*.md` by hand** — for cases where you understand a
  subsystem better than any compile pass would. Run `compile.py --all` afterwards if
  you want the LLM to integrate your edits with daily logs.

- **`/remember <query>`** — search both layers. This is *not* an LLM call by default;
  it's grep + Read. The slash command's prompt instructs Claude to do a structured
  search and pick the 1-3 most relevant entries.

---

## What you should re-read at 3am when something is broken

1. The hook is what fires on session boundaries. If wiki isn't loading, check
   `~/.claude/hooks/cwm-session-start.py` exists and is executable, and that
   `<project>/.claude/settings.json` references it.

2. The flush is what writes daily logs. If logs aren't appearing, check:
   - Is `claude-agent-sdk` installed? (`pip show claude-agent-sdk`)
   - Are flushes actually firing? Add `print` statements; flush runs detached so its
     stderr goes to `/dev/null` by default.
   - Is the dedup window swallowing them? Check `~/.claude/memory-scripts/.state/last-flush.json`.

3. The compile is what produces wiki articles. If articles aren't being created,
   run `compile.py --dry-run` to see if it thinks anything needs compiling, then
   `compile.py --file daily/<date>.md` to compile a specific log and watch the output.

4. The lint is what catches structural problems. Run `lint.py --structural-only`
   regularly; it's free.
