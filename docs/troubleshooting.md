# Troubleshooting

If something is broken, work top-to-bottom. Most issues are install-time and surface in
the first session.

---

## Wiki isn't loading at session start

**Symptom:** I open Claude Code and the agent doesn't seem to know about my project.

### Check 1: hook is installed

```bash
ls -la ~/.claude/hooks/cwm-session-start.py
```

Should exist and be executable. If not:

```bash
curl -sSL https://raw.githubusercontent.com/evkorzhavin/memory/main/install.sh | bash
```

### Check 2: hook is registered

```bash
cat .claude/settings.json | python3 -c "import json,sys; print(json.load(sys.stdin)['hooks'].get('SessionStart'))"
```

Should print a list with a command pointing to `cwm-session-start.py`. If empty or
missing, re-run the installer.

### Check 3: index.md exists and isn't empty

```bash
ls -la knowledge/index.md
wc -c knowledge/index.md
```

If `wc -c` shows 0, the hook bails (intentional). Write something into `index.md`.

### Check 4: hook actually fires

Open a new session and run:

```bash
~/.claude/hooks/cwm-session-start.py < /dev/null
```

You should see JSON on stdout with `"hookSpecificOutput"`. If you see nothing, the
hook is bailing — likely no `index.md` in `cwd`.

### Check 5: cwd at session start is your project

If you opened Claude Code from a parent directory, `cwd` won't be your project. Either
set `CWM_PROJECT_ROOT` in your environment or open Claude Code from inside the project.

---

## Daily logs aren't appearing

**Symptom:** I work for hours, close sessions, and `daily/` is empty.

### Check 1: SessionEnd hook is registered

```bash
cat .claude/settings.json | python3 -c "import json,sys; print(json.load(sys.stdin)['hooks'].get('SessionEnd'))"
```

### Check 2: claude-agent-sdk is installed

```bash
pip show claude-agent-sdk
```

Without it, `flush.py` falls back to saving the raw fragment — but only if it actually
fires. Try invoking it directly:

```bash
echo "**user**: hello\n**assistant**: hi" > /tmp/test_flush.md
python3 ~/.claude/memory-scripts/flush.py /tmp/test_flush.md test_session_id
ls daily/
```

If `daily/<today>.md` appeared, the script works — the hook isn't getting through.

### Check 3: dedup is swallowing flushes

```bash
cat ~/.claude/memory-scripts/.state/last-flush.json
```

If the same session_id appears repeatedly, you might be triggering many flushes within
the 60-second dedup window. Increase `CWM_FLUSH_DEDUP_SECONDS` or close-and-reopen
sessions less aggressively.

### Check 4: hook bailed early

Common reasons:
- `transcript_path` was empty in the hook input. (Known Claude Code edge case for
  `PreCompact`.) Manifests as silent no-op.
- `MIN_TURNS_SESSION_END=1` not met — needs at least one turn. Almost always true,
  but if you ran one tool call and closed, it might not be.

### Check 5: Claude Code didn't run the hook at all

Look at Claude Code's own logs. The harness will surface hook errors if they
occurred. If hooks ran but `flush.py` exited fast, add `print` statements to
`session-end.py` and check `~/.claude/logs/` (or wherever your harness writes).

---

## Compile is failing

**Symptom:** `compile.py` returns "FAIL (see compile-errors.log)" or runs but
no articles appear.

### Check 1: error log

```bash
cat knowledge/compile-errors.log
```

This is where every failure lands.

### Check 2: lock file stuck

If a previous compile crashed, the lock might not have been released:

```bash
ls -la ~/.claude/memory-scripts/.state/.compile.lock
```

If it exists and you're sure no compile is running:

```bash
rm ~/.claude/memory-scripts/.state/.compile.lock
```

### Check 3: state.json says "already compiled"

```bash
cat ~/.claude/memory-scripts/.state/state.json
```

If `compiled_hashes` has the date and the hash matches, compile thinks it's done.
Force re-compile:

```bash
python3 ~/.claude/memory-scripts/compile.py --file daily/<date>.md
```

### Check 4: agent wrote outside knowledge/

```bash
grep SECURITY knowledge/compile-errors.log
```

If you see entries here, the LLM tried to edit files outside the wiki dir despite the
constraint. The compile still proceeded, but you should:
1. Inspect what was written outside (probably small or unintended).
2. Revert if needed.
3. Tighten the system prompt in `compile.py` if this becomes recurring.

---

## Recursion: hooks firing each other endlessly

**Symptom:** something runs forever, or your session feels frozen.

The recursion guard is `CWM_INVOKED_BY` (and legacy `CLAUDE_INVOKED_BY`). Every
script that calls `claude-agent-sdk` sets it; every hook checks it. If you patched
the hooks and forgot the check, you can blow up the system.

```bash
# Restore the originals:
curl -sSL https://raw.githubusercontent.com/evkorzhavin/memory/main/install.sh | bash
```

If the system is currently stuck:

```bash
# Find runaway flush/compile:
ps aux | grep -E "flush\.py|compile\.py"
# Kill them all:
pkill -f "flush.py|compile.py"
```

Then check why: did you customize the hooks? Roll your changes back and re-add them
incrementally, testing the guard each time.

---

## Lint reports a million issues

**Symptom:** Hundreds of broken links / orphans / sparse articles.

This is normal early on. The wiki is grown from daily logs over weeks. Don't try to
fix everything at once — pick one check at a time:

```bash
# Free, structural — start here.
python3 ~/.claude/memory-scripts/lint.py --structural-only
```

Order I recommend:
1. **Broken links** — fix or delete. Should be 0 in steady state.
2. **Sparse articles** — these are stubs. Either flesh out or delete.
3. **Stale articles** — re-run compile. Should fix automatically.
4. **Uncompiled logs** — run compile.
5. **Orphan pages** — these are usually fine. An article with no inbound links may
   just be a recently-created concept that the index hasn't caught up to. Add a
   reference in `index.md`.
6. **Missing backlinks** — pedantic. Address only if you genuinely use the graph.
7. **Contradictions** (LLM check) — read the report, decide which version is right,
   update or delete.

---

## Memory is too noisy / picking up junk

**Symptom:** Your auto-memory `MEMORY.md` is full of weird captures.

The auto-memory under `~/.claude/projects/<id>/memory/` is *not* auto-captured by
this system — it's owned by Claude Code's own harness. If junk is appearing there,
it's the harness writing it, not us.

What this system does write:
- `knowledge/daily/<date>.md` — auto-captured conversation summaries via flush.
- `knowledge/concepts/*.md` — synthesized articles via compile.

If those are noisy:

1. **Tighten the flush prompt.** Open `~/.claude/memory-scripts/flush.py`, find the
   `FLUSH_PROMPT_*` template, make the "if nothing important, return FLUSH_OK"
   instruction more aggressive.
2. **Raise the threshold.** `CWM_MIN_TURNS_PRE_COMPACT=10` cuts down on tiny captures.
3. **Compile less often.** `CWM_COMPILE_AFTER_HOUR=23` or set it to a value that
   never triggers (`99`) and run compile manually.

---

## Where everything lives, in case you need to nuke it

```
~/.claude/hooks/cwm-*.py                              ← hooks
~/.claude/memory-scripts/                             ← engine
~/.claude/memory-scripts/.state/                      ← state (compile hashes, dedup)
~/.claude/commands/{learn,remember}.md                ← slash commands

<project>/.claude/settings.json                       ← hook registration
<project>/knowledge/                                  ← wiki content (in git)
<project>/daily/                                      ← raw transcripts
<project>/reports/                                    ← lint output

/tmp/cwm_flush_*.md, /tmp/cwm_compact_*.md            ← in-flight tempfiles (auto-deleted)
```

Total wipe and reinstall:

```bash
curl -sSL https://raw.githubusercontent.com/evkorzhavin/memory/main/uninstall.sh | bash
rm -rf knowledge daily reports
curl -sSL https://raw.githubusercontent.com/evkorzhavin/memory/main/install.sh | bash
```
